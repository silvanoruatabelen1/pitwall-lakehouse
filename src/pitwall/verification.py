"""Bronze frente al manifiesto: qué debería haber y qué diferencias hay. Funciones puras.

Bronze sólo agrega y cada extracción deja su propio archivo, así que lo que se espera de Bronze
sale de las líneas vigentes *por archivo* (``BY_PATH``), no por clave. Un archivo de Bronze sin
línea ``SUCCEEDED`` en el manifiesto es un huérfano (SPEC-001 §5).
"""

from __future__ import annotations

from collections import Counter

from pitwall.bronze import ENDPOINTS
from pitwall.expected import BY_PATH, expected_rows, latest_succeeded

# Commits que Databricks puede agregar solo y que no escriben datos nuevos.
MAINTENANCE = ("OPTIMIZE", "VACUUM START", "VACUUM END")

Key = tuple[str, int, int | None]


def expected_totals(manifest: str) -> dict[str, int]:
    """Archivos y filas que Bronze debería tener en total según el manifiesto."""
    return {
        "files": len(latest_succeeded(manifest, BY_PATH)),
        "rows": sum(expected_rows(manifest, BY_PATH).values()),
    }


def expected_key_rows(manifest: str) -> dict[Key, int]:
    """Filas de Bronze por clave: la suma de los archivos de cada clave, no sólo el último."""
    rows: Counter[Key] = Counter()
    for entry in latest_succeeded(manifest, BY_PATH):
        rows[(entry["endpoint"], entry["season"], entry["session_key"])] += entry["record_count"]
    return dict(rows)


def find_differences(
    manifest: str, file_rows: dict[str, int], key_rows: dict[Key, int]
) -> dict[str, list[str]]:
    """Diferencias entre las filas que tiene Bronze y las que dice el manifiesto.

    - ``files``: archivos del manifiesto que Bronze no tiene o tiene con otra cantidad de filas.
    - ``orphans``: ``_source_file`` de Bronze sin línea ``SUCCEEDED`` en el manifiesto.
    - ``keys``: claves con otra cantidad de filas. Las filas de un huérfano también se ven acá.
    """
    expected_files = {e["path"]: e["record_count"] for e in latest_succeeded(manifest, BY_PATH)}
    expected_keys = expected_key_rows(manifest)
    return {
        "files": sorted(
            f"{f}: Bronze {file_rows.get(f)} / manifiesto {n}"
            for f, n in expected_files.items()
            if file_rows.get(f) != n
        ),
        "orphans": sorted(
            f"{f}: {n} filas en Bronze y ninguna línea SUCCEEDED en el manifiesto"
            for f, n in file_rows.items()
            if f not in expected_files
        ),
        "keys": sorted(
            f"{k}: Bronze {key_rows.get(k)} / manifiesto {expected_keys.get(k)}"
            for k in key_rows.keys() | expected_keys.keys()
            if key_rows.get(k) != expected_keys.get(k)
        ),
    }


def metrics_comparable(run: dict) -> bool:
    """Las métricas sólo se leen del último intento de la tarea (los anteriores fallaron y no dejan
    salida). Si la tarea reintentó, los streams que cargaron en el primer intento leen 0 en el
    segundo y el contador no es comparable con el manifiesto: lo verifican los conteos de Bronze."""
    return run.get("attempts", 1) <= 1


def build_checks(
    manifest: str,
    tables: dict[str, dict],
    file_rows: dict[str, int],
    differences: dict[str, list[str]],
    run: dict,
    previous: dict | None = None,
) -> dict[str, bool]:
    """Los controles de la verificación, cada uno verdadero o falso.

    Sin ``previous`` se verifica una carga completa: el stream leyó todo el manifiesto. Con
    ``previous`` (el JSON de la verificación anterior) se verifica una corrida posterior: el
    stream sólo debe haber leído lo que el manifiesto sumó desde entonces, y nada si no sumó nada.
    """
    by_path = expected_rows(manifest, BY_PATH)
    totals = expected_totals(manifest)
    checks = {
        "la corrida terminó en SUCCESS": run["result"] == "SUCCESS",
        "filas = manifiesto (última línea por archivo)": all(
            tables[n]["row_count"] == by_path.get(n, 0) for n in ENDPOINTS
        ),
        "filas de cada archivo = su record_count": not differences["files"],
        "filas de cada clave = su record_count": not differences["keys"],
        # El total esperado va en el JSON (expected_totals): un nombre fijo permite comparar fechas.
        "_source_file distintos = archivos del manifiesto": len(file_rows) == totals["files"],
        "sin archivos huérfanos (_source_file fuera del manifiesto)": not differences["orphans"],
        "sin filas rescatadas": not any(t["rescued"] for t in tables.values()),
        "session_key / season coinciden con la ruta": not any(
            t["path_mismatch"] for t in tables.values()
        ),
        "linaje completo (CA-05)": not any(t["lineage_nulls"] for t in tables.values()),
    }
    if previous is None:
        new_rows = {n: by_path.get(n, 0) for n in ENDPOINTS}
        metrics_name = "métricas de cada stream = filas del manifiesto"
    else:
        new_rows = {
            n: by_path.get(n, 0) - previous["expected_by_path"].get(n, 0) for n in ENDPOINTS
        }
        metrics_name = "métricas de cada stream = filas nuevas del manifiesto"
    if metrics_comparable(run):
        # Sin esto, un 0 en la métrica podría ser un contador que nunca mide.
        metrics = run["stream_metrics"] or {}
        checks[metrics_name] = sorted(metrics) == sorted(ENDPOINTS) and all(
            metrics[n]["input_rows"] == new_rows[n] for n in ENDPOINTS
        )
    if previous is None:
        return checks

    before = previous["tables"]
    checks["es una corrida distinta de la anterior"] = run["run_id"] != previous["run"]["run_id"]
    checks["conteos = anteriores + filas nuevas del manifiesto (CA-06)"] = all(
        tables[n]["row_count"] == before[n]["row_count"] + new_rows[n] for n in ENDPOINTS
    )
    checks["sin commit de datos nuevo en las tablas sin filas nuevas"] = all(
        h["operation"] in MAINTENANCE
        for n in ENDPOINTS
        if not new_rows[n]
        for h in tables[n]["history"]
        if h["version"] > max(b["version"] for b in before[n]["history"])
    )
    return checks
