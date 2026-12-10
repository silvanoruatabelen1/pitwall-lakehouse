"""Paso 0 del Sprint 3: reconciliación del volumen y perfil de tipos de la carga (sólo lectura).

Script de exploración, no es código de producción. Descarga el volumen de landing a un directorio
local (fuera del repositorio) y escribe un resumen en Markdown. No modifica nada en Databricks.

    python exploration/s3_step0.py --profile pitwall --download-dir <dir> \
        --report evidence/s3/paso0_volumen.md
"""

from __future__ import annotations

import argparse
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = "/Volumes/pitwall/raw/landing"
MANIFEST = f"{ROOT}/_control/manifest.jsonl"
CATALOGS = ("meetings", "sessions")


def walk(files, directory: str):
    for item in files.list_directory_contents(directory):
        if item.is_directory:
            yield from walk(files, item.path.rstrip("/"))
        else:
            yield item.path, item.file_size


def download(profile: str, target: Path) -> dict[str, int]:
    from databricks.sdk import WorkspaceClient

    files = WorkspaceClient(profile=profile).files
    sizes = {}
    for path, size in walk(files, ROOT):
        local = (target / path.removeprefix(ROOT + "/")).resolve()
        if not local.is_relative_to(target.resolve()):
            raise ValueError("ruta del volumen fuera del directorio de descarga")
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(files.download(path).contents.read())
        sizes[path] = size
    return sizes


def type_name(value: object) -> str:
    return "null" if value is None else type(value).__name__


def path_parts(path: str) -> dict[str, str]:
    return dict(p.split("=", 1) for p in path.split("/") if "=" in p)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--download-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    sizes = download(args.profile, args.download_dir)
    local = {p: args.download_dir / p.removeprefix(ROOT + "/") for p in sizes}
    entries = [
        json.loads(line)
        for line in local[MANIFEST].read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    data_files = sorted(p for p in sizes if p.startswith(f"{ROOT}/openf1/"))
    other_files = sorted(p for p in sizes if p not in data_files and p != MANIFEST)

    # --- reconciliación -----------------------------------------------------------------
    problems: list[str] = []
    statuses = Counter(e["status"] for e in entries)
    succeeded = [e for e in entries if e["status"] == "SUCCEEDED"]
    records: dict[str, list[dict]] = {}
    for path in data_files:
        text = gzip.decompress(local[path].read_bytes()).decode("utf-8")
        records[path] = [json.loads(line) for line in text.splitlines() if line.strip()]
        if text.count("\n") != len(records[path]):
            problems.append(f"{path}: líneas vacías o falta el salto final")
    for e in succeeded:
        path = e["path"]
        if path not in sizes:
            problems.append(f"{e['endpoint']} {e['session_key']}: falta el archivo {path}")
            continue
        if len(records[path]) != e["record_count"]:
            problems.append(f"{path}: {len(records[path])} líneas != {e['record_count']}")
        if sizes[path] != e["bytes"] or local[path].stat().st_size != e["bytes"]:
            problems.append(f"{path}: {sizes[path]} bytes != {e['bytes']}")
    manifest_paths = Counter(e["path"] for e in succeeded)
    problems += [
        f"{p}: sin línea SUCCEEDED en el manifiesto" for p in data_files if p not in manifest_paths
    ]
    problems += [f"{p}: {n} líneas SUCCEEDED" for p, n in manifest_paths.items() if n > 1]
    keys = Counter((e["endpoint"], e["season"], e["session_key"]) for e in succeeded)
    problems += [f"{k}: {n} líneas SUCCEEDED para la misma clave" for k, n in keys.items() if n > 1]

    # --- perfil -------------------------------------------------------------------------
    types: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    elements: dict[str, dict[str, Counter]] = defaultdict(lambda: defaultdict(Counter))
    rows: Counter[str] = Counter()
    files_per_endpoint: Counter[str] = Counter()
    path_mismatch: Counter[str] = Counter()
    for path, items in records.items():
        parts = path_parts(path)
        endpoint = parts["endpoint"]
        files_per_endpoint[endpoint] += 1
        rows[endpoint] += len(items)
        for item in items:
            for name, value in item.items():
                types[endpoint][name][type_name(value)] += 1
                if isinstance(value, list):
                    elements[endpoint][name].update(type_name(v) for v in value)
            if "session_key" in parts and item.get("session_key") != int(parts["session_key"]):
                path_mismatch[endpoint] += 1
            if endpoint in CATALOGS and item.get("year") != int(parts["season"]):
                path_mismatch[endpoint] += 1

    # --- informe ------------------------------------------------------------------------
    per_session = [p for p in data_files if "session_key=" in p]
    out = [
        "# Paso 0 de S3: volumen de landing y tipos de la carga de 2024",
        "",
        "Generado con `exploration/s3_step0.py` (sólo lectura).",
        "",
        "## Inventario y reconciliación",
        "",
        f"- Líneas del manifiesto: {len(entries)}; por estado: {dict(statuses)}.",
        f"- Archivos de datos: {len(data_files)} ({len(per_session)} por sesión y "
        f"{len(data_files) - len(per_session)} catálogos).",
        f"- Otros archivos bajo `landing` además del manifiesto: {other_files or 'ninguno'}.",
        f"- Temporadas en las rutas: {sorted({path_parts(p)['season'] for p in data_files})}.",
        f"- Diferencias en líneas, bytes, archivos huérfanos o claves repetidas: {len(problems)}.",
        *[f"  - {p}" for p in problems],
        f"- Filas con `session_key` (o `year` en catálogos) distinto del de la ruta: "
        f"{dict(path_mismatch) or 'ninguna'}.",
        "",
        "| Endpoint | Archivos | Filas |",
        "|---|---|---|",
        *[f"| {n} | {files_per_endpoint[n]} | {rows[n]} |" for n in sorted(rows)],
        f"| **Total** | {sum(files_per_endpoint.values())} | {sum(rows.values())} |",
        "",
        "## Tipos JSON por campo (todas las filas de todos los archivos)",
        "",
        "`null %` cuenta los nulos explícitos; `ausente` son filas sin la clave. "
        "`int/float` marca tipos mezclados y `sólo nulos` los campos sin ningún valor.",
    ]
    for endpoint in sorted(types):
        out += [
            "",
            f"### {endpoint}",
            "",
            "| Campo | Tipos (sin contar nulos) | null % | ausente | Marca |",
            "|---|---|---|---|---|",
        ]
        for name in sorted(types[endpoint]):
            counts = types[endpoint][name]
            present = sorted(t for t in counts if t != "null")
            label = ", ".join(f"{t} ({counts[t]})" for t in present) or "—"
            if name in elements[endpoint]:
                label += f"; elementos: {dict(elements[endpoint][name])}"
            mark = "sólo nulos" if not present else ("**int/float**" if len(present) > 1 else "")
            absent = rows[endpoint] - sum(counts.values())
            out.append(
                f"| `{name}` | {label} | {100 * counts['null'] / rows[endpoint]:.2f} | "
                f"{absent} | {mark} |"
            )
    out += ["", "Datos de [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0.", ""]
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(out), encoding="utf-8", newline="\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
