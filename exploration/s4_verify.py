"""Verificación de S4 contra el workspace (sólo lectura): Silver frente a Bronze.

Para cada tabla calcula en SQL, sin usar el código del pipeline más que para saber qué columnas
forman la clave, cuántas filas debería haber en cada destino, y lo compara con lo que el pipeline
escribió:

    Bronze = extracción reemplazada + Silver + cuarentena + reemplazada por otro archivo
             + copia idéntica colapsada

También comprueba claves únicas y sin nulos en Silver, reglas en la cuarentena, linaje completo,
lee las métricas de expectativas del registro de eventos y, con --compare, que una segunda corrida
dé los mismos conteos.

    python exploration/s4_verify.py --profile pitwall --label corrida1
    python exploration/s4_verify.py --profile pitwall --label corrida2 \
        --compare evidence/s4/verificacion_corrida1.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from databricks.sdk import WorkspaceClient
from s3_verify import query
from s4_step0 import latest

from pitwall.silver import SPECS, TableSpec

BRONZE, SILVER = "pitwall.bronze", "pitwall.silver"
JOB_NAME, PIPELINE_NAME = "pitwall_job", "pitwall_silver"


def business_names(spec: TableSpec) -> list[str]:
    return [column.rsplit(" AS ", 1)[-1] for column in spec.columns]


def expected_destinations(run, spec: TableSpec) -> dict[str, int]:
    """Filas de la última extracción por destino, con agrupaciones y no con ventanas.

    La referencia de DQ-06 es la extracción de Bronze de la tabla de referencia (la clave
    existe), no su Silver: una fila de `drivers` en cuarentena no vuelve huérfanas a sus vueltas.
    """
    names = business_names(spec)
    typed = ", ".join(spec.columns)
    keys = ", ".join(spec.keys)
    present = " AND ".join(f"{k} IS NOT NULL" for k in spec.keys)
    orphan, joins = "FALSE", ""
    for i, ref in enumerate(spec.references):
        cols = ", ".join(ref.columns)
        on = " AND ".join(f"l.{c} = r{i}.{c}" for c in ref.columns)
        joins += f" LEFT JOIN (SELECT DISTINCT {cols} FROM {latest(ref.table)}) r{i} ON {on}"
        orphan += f" OR r{i}.{ref.columns[0]} IS NULL"
    ok_keys = ", ".join("ok." + k for k in spec.keys)
    same_key = " AND ".join(f"ok.{k} <=> newest.{k}" for k in spec.keys)
    row = run(
        f"""WITH l AS (SELECT {typed}, _source_file, _file_modified_at,
                              xxhash64({", ".join(names)}) AS h
                       FROM {latest(spec.source)}),
                 j AS (SELECT l.*, ({orphan}) AS orphan FROM l {joins}),
                 ok AS (SELECT * FROM j WHERE {present} AND NOT orphan),
                 newest AS (SELECT {keys}, max(struct(_file_modified_at, _source_file)) AS stamp
                            FROM ok GROUP BY {keys}),
                 per_key AS (
                   SELECT {ok_keys}, count(*) AS n,
                          count_if(struct(ok._file_modified_at, ok._source_file)
                                   <=> newest.stamp) AS in_newest,
                          count(DISTINCT CASE WHEN struct(ok._file_modified_at, ok._source_file)
                                                   <=> newest.stamp THEN ok.h END) AS variants
                   FROM ok JOIN newest ON {same_key} GROUP BY {ok_keys})
            SELECT (SELECT count(*) FROM l) AS latest_rows,
                   (SELECT count(*) FROM l WHERE NOT ({present})) AS null_key,
                   (SELECT count(*) FROM j WHERE {present} AND orphan) AS orphan,
                   (SELECT coalesce(sum(n - in_newest), 0) FROM per_key) AS superseded,
                   (SELECT coalesce(sum(in_newest - 1), 0) FROM per_key
                    WHERE in_newest > 1 AND variants = 1) AS exact_duplicates,
                   (SELECT coalesce(sum(in_newest), 0) FROM per_key
                    WHERE variants > 1) AS conflicting"""
    )[0]
    return {k: int(v) for k, v in row.items()}


def table_report(run, spec: TableSpec) -> dict:
    keys = ", ".join(spec.keys)
    bronze = int(run(f"SELECT count(*) AS n FROM {BRONZE}.{spec.source}")[0]["n"])
    silver = f"{SILVER}.{spec.name}"
    quarantine = f"{SILVER}.{spec.name}_quarantine"
    lineage = "_source_file IS NULL OR _ingested_at IS NULL OR _file_modified_at IS NULL"
    report = {
        "bronze": bronze,
        "silver": int(run(f"SELECT count(*) AS n FROM {silver}")[0]["n"]),
        "quarantine": int(run(f"SELECT count(*) AS n FROM {quarantine}")[0]["n"]),
        "duplicate_keys_in_silver": int(
            run(
                f"""SELECT count(*) AS n FROM (SELECT {keys} FROM {silver}
                                               GROUP BY {keys} HAVING count(*) > 1)"""
            )[0]["n"]
        ),
        "null_keys_in_silver": int(
            run(
                f"SELECT count(*) AS n FROM {silver} WHERE "
                + " OR ".join(f"{k} IS NULL" for k in spec.keys)
            )[0]["n"]
        ),
        "silver_lineage_nulls": int(
            run(f"SELECT count(*) AS n FROM {silver} WHERE {lineage} OR _processed_at IS NULL")[0][
                "n"
            ]
        ),
        "quarantine_lineage_nulls": int(
            run(f"SELECT count(*) AS n FROM {quarantine} WHERE {lineage} OR _processed_at IS NULL")[
                0
            ]["n"]
        ),
        "quarantine_without_rule": int(
            run(
                f"SELECT count(*) AS n FROM {quarantine} "
                "WHERE _failed_rules IS NULL OR size(_failed_rules) = 0"
            )[0]["n"]
        ),
        "quarantine_by_rule": {
            r["rule"]: int(r["n"])
            for r in run(
                f"""SELECT rule, count(*) AS n FROM {quarantine}
                    LATERAL VIEW explode(_failed_rules) t AS rule GROUP BY rule"""
            )
        },
    }
    expected = expected_destinations(run, spec)
    report["expected"] = expected
    report["replaced_extraction"] = bronze - expected["latest_rows"]
    report["superseded"] = expected["superseded"]
    report["exact_duplicates"] = expected["exact_duplicates"]
    report["pipeline_latest_rows"], report["pipeline_replaced_rows"] = extraction_counts(
        run, spec.name
    )
    return report


def extraction_counts(run, table: str) -> tuple[int, int]:
    row = run(
        f"SELECT latest_rows, replaced_rows FROM {SILVER}.dq_extractions "
        f"WHERE silver_table = '{table}'"
    )[0]
    return int(row["latest_rows"]), int(row["replaced_rows"])


def latest_job_run(w: WorkspaceClient) -> dict:
    job = next(w.jobs.list(name=JOB_NAME))
    run = w.jobs.get_run(next(w.jobs.list_runs(job_id=job.job_id, limit=1)).run_id)
    attempts: dict[str, int] = {}
    for task in run.tasks:
        attempts[task.task_key] = attempts.get(task.task_key, 0) + 1
    return {
        "run_id": run.run_id,
        "result": run.state.result_state.value if run.state.result_state else None,
        "attempts_by_task": attempts,
        "tasks": {
            t.task_key: t.state.result_state.value for t in run.tasks if t.state.result_state
        },
    }


def expectation_metrics(w: WorkspaceClient, run) -> list[dict]:
    """Aprobadas y falladas por expectativa en la última actualización (registro de eventos)."""
    pipeline = next(iter(w.pipelines.list_pipelines(filter=f"name LIKE '{PIPELINE_NAME}'")))
    log = f"event_log('{pipeline.pipeline_id}')"
    schema = (
        "array<struct<name: string, dataset: string, passed_records: bigint, "
        "failed_records: bigint>>"
    )
    return run(
        f"""WITH u AS (SELECT origin.update_id AS id FROM {log}
                       WHERE event_type = 'create_update' ORDER BY timestamp DESC LIMIT 1)
            SELECT e.dataset, e.name AS expectation, sum(e.passed_records) AS passed,
                   sum(e.failed_records) AS failed
            FROM (SELECT explode(from_json(details:flow_progress:data_quality:expectations,
                                           '{schema}')) AS e
                  FROM {log}, u
                  WHERE event_type = 'flow_progress' AND origin.update_id = u.id)
            GROUP BY 1, 2 ORDER BY 1, 2"""
    )


def checks(tables: dict, metrics: list[dict], run_info: dict, previous: dict | None) -> dict:
    result = {"el job terminó en SUCCESS": run_info["result"] == "SUCCESS"}
    for name, t in tables.items():
        e = t["expected"]
        result[f"{name}: sin claves repetidas ni nulas en Silver"] = (
            t["duplicate_keys_in_silver"] == 0 and t["null_keys_in_silver"] == 0
        )
        result[f"{name}: Bronze = reemplazada + Silver + cuarentena + superseded + duplicado"] = (
            t["bronze"]
            == t["replaced_extraction"]
            + t["silver"]
            + t["quarantine"]
            + t["superseded"]
            + t["exact_duplicates"]
        )
        result[f"{name}: Silver y cuarentena coinciden con el cálculo independiente"] = (
            t["quarantine"] == e["null_key"] + e["orphan"] + e["conflicting"]
            and t["silver"]
            == e["latest_rows"] - t["quarantine"] - e["superseded"] - e["exact_duplicates"]
        )
        result[f"{name}: dq_extractions coincide con Bronze"] = (
            t["pipeline_latest_rows"] == e["latest_rows"]
            and t["pipeline_replaced_rows"] == t["replaced_extraction"]
        )
        result[f"{name}: linaje completo y toda fila en cuarentena con su regla"] = (
            t["silver_lineage_nulls"] == 0
            and t["quarantine_lineage_nulls"] == 0
            and t["quarantine_without_rule"] == 0
        )
    result["hay métricas de expectativas"] = bool(metrics)
    if previous:
        result["es una corrida distinta de la anterior"] = (
            run_info["run_id"] != previous["run"]["run_id"]
        )
        result["conteos iguales a los de la corrida anterior (CA-06)"] = all(
            tables[n][k] == previous["tables"][n][k]
            for n in tables
            for k in (
                "bronze",
                "silver",
                "quarantine",
                "replaced_extraction",
                "superseded",
                "exact_duplicates",
            )
        )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--compare", type=Path)
    args = parser.parse_args()

    w = WorkspaceClient(profile=args.profile)
    warehouse = next(iter(w.warehouses.list())).id

    def run(statement: str) -> list[dict]:
        return query(w, warehouse, statement)

    tables = {spec.name: table_report(run, spec) for spec in SPECS}
    run_info = latest_job_run(w)
    try:
        metrics = expectation_metrics(w, run)
    except Exception as exc:  # el registro de eventos puede no estar al alcance del warehouse
        print(f"AVISO: no pude leer el registro de eventos: {str(exc)[:300]}")
        metrics = []
    previous = json.loads(args.compare.read_text(encoding="utf-8")) if args.compare else None
    verdicts = checks(tables, metrics, run_info, previous)

    out = Path(f"evidence/s4/verificacion_{args.label}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {"run": run_info, "tables": tables, "metrics": metrics, "checks": verdicts}
    out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    lines: list[str] = []

    def emit(text: str = "") -> None:
        print(text)
        lines.append(text)

    emit("| Tabla | Bronze | Reempl. | Silver | Cuarentena | Superseded | Idénticas | Repetidas |")
    emit("|---|---|---|---|---|---|---|---|")
    for n, t in tables.items():
        emit(
            f"| {n} | {t['bronze']} | {t['replaced_extraction']} | {t['silver']} | "
            f"{t['quarantine']} | {t['superseded']} | {t['exact_duplicates']} | "
            f"{t['duplicate_keys_in_silver']} |"
        )
    emit(f"\nJob: {run_info}\n")
    emit("| Dataset | Expectativa | Aprobadas | Falladas |\n|---|---|---|---|")
    for m in metrics:
        emit(f"| {m['dataset']} | {m['expectation']} | {m['passed']} | {m['failed']} |")
    emit()
    for name, ok in verdicts.items():
        emit(f"{'OK  ' if ok else 'FALLA'} {name}")
    markdown = "\n".join(lines) + "\n"
    out.with_suffix(".md").write_text(markdown, encoding="utf-8", newline="\n")
    return 0 if all(verdicts.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
