"""Paso 0 de la carga incremental de S3: archivos nuevos del volumen frente a Bronze (sólo lectura).

Script de exploración, no es código de producción. Descarga sólo los archivos que no estaban en la
copia de referencia del volumen (la del Paso 0), reconcilia el manifiesto con ellos, compara los
tipos JSON de cada campo con los de la carga anterior y con los tipos reales de las tablas de
Bronze, y escribe un informe en Markdown. No modifica nada en Databricks.

    python exploration/s3_incremental_step0.py --profile pitwall --baseline-dir <copia del Paso 0> \
        --download-dir <dir vacío> --report evidence/s3/paso0_2025.md
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from s3_step0 import MANIFEST, ROOT, path_parts, type_name, walk
from s3_verify import query

from pitwall.bronze import ENDPOINTS

NEW_SEASON, REF_SEASON = "2025", "2024"
LINEAGE = {"_rescued_data", "_source_file", "_ingested_at", "_file_modified_at", "season"}
NAME = re.compile(r"^part-(?P<run>.+)\.json\.gz$")


def read_records(path: Path) -> list[dict]:
    text = gzip.decompress(path.read_bytes()).decode("utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def is_iso(text: str) -> bool:
    try:
        datetime.fromisoformat(text)
    except ValueError:
        return False
    return True


def profile(files: dict[str, Path]) -> dict[str, dict[str, dict]]:
    """Por endpoint y campo: tipos JSON sin nulos, tipos de elementos, filas, nulos y fechas ISO."""
    result: dict[str, dict[str, dict]] = defaultdict(
        lambda: defaultdict(lambda: {"types": Counter(), "elements": Counter(), "iso": Counter()})
    )
    for path, local in files.items():
        endpoint = path_parts(path)["endpoint"]
        for record in read_records(local):
            for name, value in record.items():
                cell = result[endpoint][name]
                cell["types"][type_name(value)] += 1
                if isinstance(value, list):
                    cell["elements"].update(type_name(v) for v in value)
                if isinstance(value, str):
                    cell["iso"]["ok" if is_iso(value) else "no"] += 1
    return result


def non_null(cell: dict) -> set[str]:
    return {t for t in cell["types"] if t != "null"}


def problems_for(cell: dict, spark_type: str) -> list[str]:
    """Qué valores de 2025 no entrarían en una columna de Bronze de ese tipo (irían a rescue)."""
    kind = spark_type.lower()
    types = non_null(cell)
    if kind in ("bigint", "int", "smallint", "tinyint"):
        return [f"{t} en columna {kind}" for t in sorted(types - {"int"})]
    if kind in ("double", "float") or kind.startswith("decimal"):
        return [f"{t} en columna {kind}" for t in sorted(types - {"int", "float"})]
    if kind == "boolean":
        return [f"{t} en columna boolean" for t in sorted(types - {"bool"})]
    if kind in ("timestamp", "date"):
        bad = [f"{t} en columna {kind}" for t in sorted(types - {"str"})]
        if cell["iso"]["no"]:
            bad.append(f"{cell['iso']['no']} textos que no son fecha ISO en columna {kind}")
        return bad
    if kind == "string":
        return [f"{t} en columna string" for t in sorted(types & {"list", "dict"})]
    if kind.startswith("array<"):
        inner = kind[len("array<") : -1]
        bad = [f"{t} en columna {kind}" for t in sorted(types - {"list"})]
        element_ok = {"bigint": {"int"}, "double": {"int", "float"}, "string": {"str"}}.get(inner)
        if element_ok is not None and "list" in types:
            bad += [
                f"elemento {t} en columna {kind}"
                for t in sorted(
                    set(cell["elements"]) - element_ok - {"null"}
                )  # un array admite nulos
            ]
        return bad
    return [f"tipo de Bronze sin regla: {kind}"]


def bronze_schema(w, warehouse: str, endpoint: str) -> dict[str, str]:
    rows = query(w, warehouse, f"DESCRIBE TABLE pitwall.bronze.{endpoint}")
    schema = {}
    for row in rows:
        if not row["col_name"] or row["col_name"].startswith("#"):
            break  # el bloque de particiones o de metadatos
        schema[row["col_name"]] = row["data_type"]
    return schema


def main() -> None:
    from databricks.sdk import WorkspaceClient

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--baseline-dir", type=Path, required=True)
    parser.add_argument("--download-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    w = WorkspaceClient(profile=args.profile)
    base = {
        f"{ROOT}/{p.relative_to(args.baseline_dir).as_posix()}": p
        for p in args.baseline_dir.rglob("*")
        if p.is_file()
    }
    sizes = dict(walk(w.files, ROOT))
    new_paths = sorted(p for p in sizes if p not in base and p != MANIFEST)
    local_new: dict[str, Path] = {}
    for path in [MANIFEST, *new_paths]:
        local = args.download_dir / path.removeprefix(ROOT + "/")
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(w.files.download(path).contents.read())
        local_new[path] = local

    problems: list[str] = []
    # --- manifiesto: las líneas anteriores no cambian ---------------------------------------
    old_bytes = base[MANIFEST].read_bytes()
    new_bytes = local_new[MANIFEST].read_bytes()
    old_lines = old_bytes.decode("utf-8").splitlines()
    new_lines = new_bytes.decode("utf-8").splitlines()
    identical = new_bytes.startswith(old_bytes)
    if not identical:
        problems.append("el manifiesto actual no empieza con los bytes del manifiesto anterior")
    entries = [json.loads(line) for line in new_lines[len(old_lines) :]]
    pending = [
        (e["endpoint"], e["session_key"], e["status"])
        for e in entries
        if e["status"] != "SUCCEEDED"
    ]

    # --- archivos de 2024: mismo tamaño que en la copia de referencia -----------------------
    changed = [
        p for p, local in base.items() if p != MANIFEST and sizes.get(p) != local.stat().st_size
    ]
    problems += [f"{p}: cambió de tamaño o ya no está" for p in changed]

    # --- archivos nuevos contra sus líneas ---------------------------------------------------
    succeeded = [e for e in entries if e["status"] == "SUCCEEDED"]
    by_path = {e["path"]: e for e in succeeded if e["path"]}
    runs = {e["run_id"] for e in entries}
    for path in new_paths:
        entry = by_path.get(path)
        match = NAME.match(path.rsplit("/", 1)[1])
        if entry is None:
            problems.append(f"{path}: sin línea SUCCEEDED en el manifiesto (huérfano)")
            continue
        if not match or match["run"] != entry["run_id"]:
            problems.append(f"{path}: el nombre no es part-<run_id> del manifiesto")
        count = len(read_records(local_new[path]))
        if count != entry["record_count"]:
            problems.append(f"{path}: {count} líneas != {entry['record_count']}")
        if sizes[path] != entry["bytes"] or local_new[path].stat().st_size != entry["bytes"]:
            problems.append(f"{path}: {sizes[path]} bytes != {entry['bytes']}")
        if entry["sha256"] is None:
            problems.append(f"{path}: sin sha256")
    problems += [f"{p}: falta el archivo" for p in by_path if p not in sizes]
    problems += [
        f"{k}: {n} líneas SUCCEEDED para la misma clave"
        for k, n in Counter(
            (e["endpoint"], e["season"], e["session_key"]) for e in succeeded
        ).items()
        if n > 1
    ]

    per_session = [e for e in succeeded if e["session_key"] is not None]
    keys = {e["session_key"] for e in per_session}
    partitions = Counter(e["session_key"] for e in per_session)
    catalogs = sorted(e["endpoint"] for e in succeeded if e["session_key"] is None)
    seasons = sorted({e["season"] for e in entries})
    if any(n != 6 for n in partitions.values()):
        problems.append("hay sesiones sin los seis endpoints")
    sessions_2025 = {
        r["session_key"]
        for p, local in local_new.items()
        if "endpoint=sessions" in p
        for r in read_records(local)
        if r.get("session_name") == "Race"
    }
    missing_races = sorted(keys - sessions_2025)
    if missing_races:
        problems.append(f"sesiones fuera del catálogo sessions de 2025: {missing_races}")

    # --- tipos: 2025 frente a 2024 y frente a Bronze ----------------------------------------
    new_profile = profile({p: local_new[p] for p in new_paths})
    ref_files = {
        p: local for p, local in base.items() if p != MANIFEST and f"/season={REF_SEASON}/" in p
    }
    ref_profile = profile(ref_files)
    warehouse = next(iter(w.warehouses.list())).id
    schemas = {n: bronze_schema(w, warehouse, n) for n in ENDPOINTS}

    new_fields: list[str] = []
    gone_fields: list[str] = []
    type_changes: list[str] = []
    rescued: list[str] = []
    mixed: list[str] = []
    for endpoint in sorted(ENDPOINTS):
        now, before, schema = new_profile[endpoint], ref_profile[endpoint], schemas[endpoint]
        for name in sorted(now.keys() | before.keys()):
            if name not in before:
                new_fields.append(f"{endpoint}.{name}: {sorted(non_null(now[name]))}")
            elif name not in now:
                gone_fields.append(f"{endpoint}.{name}: {sorted(non_null(before[name]))}")
            elif non_null(now[name]) != non_null(before[name]):
                type_changes.append(
                    f"{endpoint}.{name}: 2024 {sorted(non_null(before[name]))} -> "
                    f"2025 {sorted(non_null(now[name]))}"
                )
            if name in now and len(non_null(now[name])) > 1:
                mixed.append(f"{endpoint}.{name}: {sorted(non_null(now[name]))}")
            if name in now and name in schema and name not in LINEAGE:
                rescued += [
                    f"{endpoint}.{name}: {p}" for p in problems_for(now[name], schema[name])
                ]
            if name in now and name not in schema:
                pass  # ya figura en new_fields o falta en Bronze: lo informa 'bronze_missing'
    bronze_missing = [
        f"{endpoint}.{name}: {sorted(non_null(new_profile[endpoint][name]))}"
        for endpoint in sorted(ENDPOINTS)
        for name in sorted(new_profile[endpoint])
        if name not in schemas[endpoint]
    ]
    bronze_unused = [
        f"{endpoint}.{name}"
        for endpoint in sorted(ENDPOINTS)
        for name in sorted(schemas[endpoint])
        if name not in new_profile[endpoint] and name not in LINEAGE
    ]

    rows = Counter()
    files_n = Counter()
    for path in new_paths:
        endpoint = path_parts(path)["endpoint"]
        files_n[endpoint] += 1
        rows[endpoint] += by_path[path]["record_count"] if path in by_path else 0

    def bullets(items: list[str]) -> list[str]:
        return [f"  - {i}" for i in items] or ["  - ninguno"]

    manifest_sha = hashlib.sha256(new_bytes).hexdigest()
    out = [
        "# Paso 0 de la carga incremental de S3: archivos nuevos del volumen",
        "",
        "Generado con `exploration/s3_incremental_step0.py` (sólo lectura).",
        "",
        "## Manifiesto y volumen",
        "",
        f"- Líneas del manifiesto: {len(old_lines)} antes, {len(new_lines)} ahora "
        f"({len(entries)} nuevas); sha256 actual `{manifest_sha}`.",
        f"- Las {len(old_lines)} líneas anteriores, idénticas byte a byte: "
        f"{'sí' if identical else '**NO**'}.",
        f"- Corridas de las líneas nuevas: {sorted(runs)}; temporadas: {seasons}.",
        f"- Estados de las líneas nuevas: {dict(Counter(e['status'] for e in entries))}.",
        f"- Pares FAILED o EMPTY: {pending or 'ninguno'}.",
        f"- Archivos nuevos en el volumen: {len(new_paths)}; los {len(base) - 1} de 2024 conservan "
        f"su tamaño: {'sí' if not changed else '**NO**'}.",
        f"- Nombre de los archivos nuevos: `part-<run_id>.json.gz` con el run_id de su línea: "
        f"{'sí' if not any('nombre' in p for p in problems) else '**NO**'}.",
        f"- Sesiones por endpoint: {len(keys)} sesiones, cada una con "
        f"{sorted(set(partitions.values()))} endpoints -> {len(per_session)} particiones "
        "por sesión.",
        f"- Catálogos: {catalogs}.",
        f"- Diferencias (líneas, bytes, nombres, huérfanos, claves repetidas): {len(problems)}.",
        *[f"  - {p}" for p in problems],
        "",
        "| Endpoint | Archivos | Filas (record_count) |",
        "|---|---|---|",
        *[f"| {n} | {files_n[n]} | {rows[n]} |" for n in sorted(rows)],
        f"| **Total** | {sum(files_n.values())} | {sum(rows.values())} |",
        "",
        f"## Tipos JSON de {NEW_SEASON} frente a {REF_SEASON} y a las tablas de Bronze",
        "",
        f"- Campos nuevos en {NEW_SEASON} (no estaban en {REF_SEASON}):",
        *bullets(new_fields),
        f"- Campos de {REF_SEASON} que desaparecen en {NEW_SEASON}:",
        *bullets(gone_fields),
        "- Campos cuyo tipo JSON cambió:",
        *bullets(type_changes),
        f"- Campos con tipos mezclados dentro de {NEW_SEASON}:",
        *bullets(mixed),
        "",
        "### Efecto esperado en la carga",
        "",
        "- Columnas de 2025 que no existen en la tabla de Bronze (evolución de esquema: el stream "
        "falla una vez con UNKNOWN_FIELD_EXCEPTION, actualiza el esquema y el reintento carga):",
        *bullets(bronze_missing),
        "- Valores de 2025 que no entran en el tipo actual de la columna "
        "(irían a `_rescued_data`):",
        *bullets(rescued),
        "- Columnas de Bronze sin ningún valor en 2025 (quedan nulas):",
        *bullets(bronze_unused),
        "",
        "Datos de [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0.",
        "",
    ]
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(out), encoding="utf-8", newline="\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
