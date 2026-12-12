"""Verificación del Sprint 3 contra el workspace (sólo lectura): Bronze frente al manifiesto.

Consulta el SQL warehouse, lee el manifiesto y las métricas de la última corrida de pitwall_job.
Los totales esperados salen del manifiesto, no de números fijos. Con --compare, contra el JSON de
la verificación anterior, comprueba que la corrida sólo haya cargado lo que el manifiesto sumó desde
entonces (nada, si no sumó nada). Informa como diferencia todo _source_file que no esté en el
manifiesto (archivo huérfano).

    python exploration/s3_verify.py --profile pitwall --label corrida1
    python exploration/s3_verify.py --profile pitwall --label corrida2 \
        --compare evidence/s3/verificacion_corrida1.json
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState

from pitwall.bronze import ENDPOINTS
from pitwall.expected import BY_KEY, BY_PATH, expected_rows
from pitwall.verification import (
    build_checks,
    expected_totals,
    find_differences,
    metrics_comparable,
)

MANIFEST = "/Volumes/pitwall/raw/landing/_control/manifest.jsonl"
CATALOGS = ("meetings", "sessions")
JOB_NAME = "pitwall_job"


def query(w: WorkspaceClient, warehouse: str, statement: str) -> list[dict]:
    response = w.statement_execution.execute_statement(
        statement=statement, warehouse_id=warehouse, wait_timeout="50s"
    )
    while response.status.state in (StatementState.PENDING, StatementState.RUNNING):
        time.sleep(2)
        response = w.statement_execution.get_statement(response.statement_id)
    if response.status.state != StatementState.SUCCEEDED:
        raise RuntimeError(f"consulta fallida: {response.status.error.message[:300]}")
    names = [column.name for column in response.manifest.schema.columns]
    rows = response.result.data_array or []
    return [dict(zip(names, row, strict=True)) for row in rows]


def table_report(w: WorkspaceClient, warehouse: str, endpoint: str) -> dict:
    table = f"pitwall.bronze.{endpoint}"
    if endpoint in CATALOGS:
        mismatch = "NOT (season <=> year)"
    else:
        mismatch = (
            "NOT (try_cast(regexp_extract(_source_file, 'session_key=([0-9]+)', 1) AS BIGINT) "
            "<=> session_key)"
        )
    counts = query(
        w,
        warehouse,
        f"""SELECT count(*) AS row_count,
                   count(DISTINCT _source_file) AS files,
                   count_if(_rescued_data IS NOT NULL) AS rescued,
                   count_if(_source_file IS NULL OR _ingested_at IS NULL
                            OR _file_modified_at IS NULL) AS lineage_nulls,
                   count_if({mismatch}) AS path_mismatch
            FROM {table}""",
    )[0]
    report = {name: int(value) for name, value in counts.items()}
    history = query(w, warehouse, f"DESCRIBE HISTORY {table}")
    report["history"] = [
        {
            "version": int(h["version"]),
            "operation": h["operation"],
            "rows_written": int(json.loads(h["operationMetrics"] or "{}").get("numOutputRows", 0)),
        }
        for h in history
    ]
    report["rows_by_file"] = {
        (r["f"] or "<_source_file NULL>").removeprefix("dbfs:"): int(r["n"])
        for r in query(
            w, warehouse, f"SELECT _source_file AS f, count(*) AS n FROM {table} GROUP BY 1"
        )
    }
    # La clave de un catálogo en el manifiesto no tiene session_key.
    key = "CAST(NULL AS BIGINT)" if endpoint in CATALOGS else "session_key"
    report["rows_by_key"] = [
        [
            None if r["season"] is None else int(r["season"]),
            None if r["k"] is None else int(r["k"]),
            int(r["n"]),
        ]
        for r in query(
            w,
            warehouse,
            f"SELECT season, {key} AS k, count(*) AS n FROM {table} GROUP BY 1, 2",
        )
    ]
    if report["rescued"]:
        report["rescued_sample"] = query(
            w,
            warehouse,
            f"SELECT _rescued_data FROM {table} WHERE _rescued_data IS NOT NULL LIMIT 5",
        )
    return report


def last_run(w: WorkspaceClient) -> dict:
    job = next(w.jobs.list(name=JOB_NAME))
    run_id = next(w.jobs.list_runs(job_id=job.job_id, limit=1)).run_id
    run = w.jobs.get_run(run_id)
    if run.state.result_state is None:
        raise SystemExit("la última corrida del job todavía no terminó")
    attempt = max(run.tasks, key=lambda task: task.attempt_number or 0)
    output = w.jobs.get_run_output(attempt.run_id).notebook_output
    return {
        "run_id": run_id,
        "result": run.state.result_state.value,
        "attempts": len(run.tasks),
        "task_seconds": (attempt.execution_duration or 0) / 1000,
        "stream_metrics": json.loads(output.result) if output and output.result else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()

    w = WorkspaceClient(profile=args.profile)
    warehouse = next(iter(w.warehouses.list())).id
    manifest = w.files.download(MANIFEST).contents.read().decode("utf-8")
    by_path, by_key = expected_rows(manifest, BY_PATH), expected_rows(manifest, BY_KEY)
    tables = {name: table_report(w, warehouse, name) for name in ENDPOINTS}
    run = last_run(w)

    file_rows = {f: n for t in tables.values() for f, n in t.pop("rows_by_file").items()}
    key_rows = {
        (name, season, session): n
        for name, t in tables.items()
        for season, session, n in t.pop("rows_by_key")
    }
    differences = find_differences(manifest, file_rows, key_rows)
    previous = json.loads(args.compare.read_text(encoding="utf-8")) if args.compare else None
    checks = build_checks(manifest, tables, file_rows, differences, run, previous)

    report = {
        "run": run,
        "source_files_distinct": len(file_rows),
        "expected_totals": expected_totals(manifest),
        "differences": differences,
        "expected_by_path": by_path,
        "expected_by_key": by_key,
        "tables": tables,
        "checks": checks,
    }
    out = Path(f"evidence/s3/verificacion_{args.label}.json")
    out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    print("| Tabla | Filas | Esperadas | Archivos | Rescatadas | Linaje nulo | Ruta ≠ | Versión |")
    print("|---|---|---|---|---|---|---|---|")
    for n, t in tables.items():
        print(
            f"| {n} | {t['row_count']} | {by_path.get(n, 0)} | {t['files']} | {t['rescued']} | "
            f"{t['lineage_nulls']} | {t['path_mismatch']} | "
            f"{max(h['version'] for h in t['history'])} |"
        )
    totals = expected_totals(manifest)
    print(
        f"\n_source_file distintos: {len(file_rows)} (manifiesto: {totals['files']}); "
        f"filas esperadas: {totals['rows']}; corrida: {run}"
    )
    if not metrics_comparable(run):
        print(
            f"AVISO: la tarea reintentó ({run['attempts']} intentos); las métricas del stream "
            "no se comparan con el manifiesto, lo verifican los conteos de Bronze."
        )
    for kind, found in differences.items():
        for line in found[:20]:
            print(f"DIFERENCIA ({kind}) {line}")
    for name, ok in checks.items():
        print(f"{'OK  ' if ok else 'FALLA'} {name}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
