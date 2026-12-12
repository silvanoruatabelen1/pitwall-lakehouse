"""Verificación de Bronze frente al manifiesto, con datos armados a mano: sin red ni Databricks."""

from ingestion.manifest import Entry, dump_manifest
from ingestion.openf1_urls import Outcome
from pitwall.bronze import ENDPOINTS
from pitwall.expected import BY_PATH, expected_rows, latest_succeeded
from pitwall.verification import build_checks, expected_totals, find_differences


def entry(endpoint="laps", session_key=1, count=10, path=None, status=Outcome.SUCCEEDED):
    return Entry(
        season=2025,
        endpoint=endpoint,
        session_key=session_key,
        status=status,
        record_count=count,
        bytes=1,
        sha256=None,
        path=path,
        extracted_at="2026-12-10T00:00:00+00:00",
        api_url="https://example.test",
        run_id="r",
    )


def table(rows=0):
    return {
        "row_count": rows,
        "rescued": 0,
        "lineage_nulls": 0,
        "path_mismatch": 0,
        "history": [{"version": 0, "operation": "STREAMING UPDATE"}],
    }


def bronze_for(manifest: str):
    """Lo que Bronze tendría si hubiera cargado exactamente el manifiesto."""
    latest = latest_succeeded(manifest, BY_PATH)
    file_rows = {e["path"]: e["record_count"] for e in latest}
    key_rows: dict = {}
    for e in latest:
        k = (e["endpoint"], e["season"], e["session_key"])
        key_rows[k] = key_rows.get(k, 0) + e["record_count"]
    rows = expected_rows(manifest, BY_PATH)
    tables = {n: table(rows.get(n, 0)) for n in ENDPOINTS}
    return tables, file_rows, key_rows


def run(result="SUCCESS", run_id=1, metrics=None, attempts=1):
    return {"run_id": run_id, "result": result, "stream_metrics": metrics, "attempts": attempts}


def full_load_metrics(manifest):
    rows = expected_rows(manifest, BY_PATH)
    return {n: {"input_rows": rows.get(n, 0)} for n in ENDPOINTS}


# Un par re-extraído (dos archivos para la misma clave) y un catálogo.
BASE = [
    entry("laps", 1, 10, "laps/1/part-0000"),
    entry("laps", 1, 11, "laps/1/part-run2"),
    entry("pit", 1, 3, "pit/1/part-0000"),
    entry("sessions", None, 24, "sessions/part-0000"),
]
MANIFEST = dump_manifest(BASE)


def test_the_expected_totals_come_from_the_manifest_not_from_fixed_numbers():
    assert expected_totals(MANIFEST) == {"files": 4, "rows": 48}
    bigger = dump_manifest([*BASE, entry("laps", 2, 5, "laps/2/part-run3")])
    assert expected_totals(bigger) == {"files": 5, "rows": 53}


def test_a_re_extracted_key_expects_the_rows_of_both_files():
    tables, file_rows, key_rows = bronze_for(MANIFEST)
    assert key_rows[("laps", 2025, 1)] == 21
    assert find_differences(MANIFEST, file_rows, key_rows) == {
        "files": [],
        "orphans": [],
        "keys": [],
    }


def test_an_empty_extraction_leaves_no_file_to_expect():
    manifest = dump_manifest([*BASE, entry("laps", 2, 0, None), entry("pit", 2, 0, None)])
    _, file_rows, key_rows = bronze_for(manifest)
    assert expected_totals(manifest)["files"] == 4
    found = find_differences(manifest, file_rows, key_rows)
    assert found["files"] == [] and found["keys"] == []


def test_a_bronze_file_not_in_the_manifest_is_reported_as_orphan():
    _, file_rows, key_rows = bronze_for(MANIFEST)
    file_rows["laps/1/part-huerfano"] = 7
    key_rows[("laps", 2025, 1)] += 7
    found = find_differences(MANIFEST, file_rows, key_rows)
    assert len(found["orphans"]) == 1
    assert found["orphans"][0].startswith("laps/1/part-huerfano: 7 filas")
    assert found["files"] == []
    assert len(found["keys"]) == 1  # sus filas también se ven en la clave


def test_a_manifest_file_missing_or_with_other_rows_is_a_file_difference():
    _, file_rows, key_rows = bronze_for(MANIFEST)
    del file_rows["pit/1/part-0000"]
    file_rows["laps/1/part-run2"] = 9
    found = find_differences(MANIFEST, file_rows, key_rows)
    assert found["files"] == [
        "laps/1/part-run2: Bronze 9 / manifiesto 11",
        "pit/1/part-0000: Bronze None / manifiesto 3",
    ]
    assert found["orphans"] == []


def test_a_full_load_passes_every_check():
    tables, file_rows, key_rows = bronze_for(MANIFEST)
    differences = find_differences(MANIFEST, file_rows, key_rows)
    checks = build_checks(
        MANIFEST, tables, file_rows, differences, run(metrics=full_load_metrics(MANIFEST))
    )
    assert all(checks.values()), [name for name, ok in checks.items() if not ok]
    assert "_source_file distintos = archivos del manifiesto" in checks


def test_an_orphan_file_fails_the_checks_that_name_it():
    tables, file_rows, key_rows = bronze_for(MANIFEST)
    file_rows["laps/1/part-huerfano"] = 7
    tables["laps"]["row_count"] += 7
    differences = find_differences(MANIFEST, file_rows, key_rows)
    checks = build_checks(MANIFEST, tables, file_rows, differences, run(metrics={}))
    assert not checks["sin archivos huérfanos (_source_file fuera del manifiesto)"]
    assert not checks["_source_file distintos = archivos del manifiesto"]
    assert not checks["filas = manifiesto (última línea por archivo)"]


def test_an_endpoint_without_rows_in_the_manifest_expects_zero_input_rows():
    """``pit`` y ``weather`` no están en BASE: el stream los lee con 0 filas y eso es correcto."""
    tables, file_rows, key_rows = bronze_for(MANIFEST)
    differences = find_differences(MANIFEST, file_rows, key_rows)
    metrics = full_load_metrics(MANIFEST)
    assert metrics["weather"] == {"input_rows": 0}
    checks = build_checks(MANIFEST, tables, file_rows, differences, run(metrics=metrics))
    assert checks["métricas de cada stream = filas del manifiesto"]
    del metrics["weather"]  # un stream sin métrica no es un stream que leyó 0
    checks = build_checks(MANIFEST, tables, file_rows, differences, run(metrics=metrics))
    assert not checks["métricas de cada stream = filas del manifiesto"]


def test_a_first_load_that_read_less_than_the_manifest_fails_the_metrics_check():
    tables, file_rows, key_rows = bronze_for(MANIFEST)
    differences = find_differences(MANIFEST, file_rows, key_rows)
    metrics = full_load_metrics(MANIFEST)
    metrics["laps"]["input_rows"] -= 1
    checks = build_checks(MANIFEST, tables, file_rows, differences, run(metrics=metrics))
    assert not checks["métricas de cada stream = filas del manifiesto"]


def test_a_retried_task_skips_the_stream_metrics_but_keeps_the_row_counts():
    """Los streams que cargaron en el primer intento leen 0 en el segundo: el contador no sirve,
    pero los conteos de Bronze siguen verificando la carga."""
    tables, file_rows, key_rows = bronze_for(MANIFEST)
    differences = find_differences(MANIFEST, file_rows, key_rows)
    partial = {n: {"input_rows": 0} for n in ENDPOINTS}  # lo que lee el segundo intento
    checks = build_checks(
        MANIFEST, tables, file_rows, differences, run(metrics=partial, attempts=2)
    )
    assert "métricas de cada stream = filas del manifiesto" not in checks
    assert all(checks.values())

    tables["laps"]["row_count"] -= 1
    checks = build_checks(
        MANIFEST, tables, file_rows, differences, run(metrics=partial, attempts=2)
    )
    assert not checks["filas = manifiesto (última línea por archivo)"]


def test_a_retried_task_after_a_backfill_skips_the_metrics_too():
    after = dump_manifest([*BASE, entry("laps", 2, 5, "laps/2/part-run3")])
    tables, _, _ = bronze_for(after)
    tables["laps"]["history"].append({"version": 1, "operation": "STREAMING UPDATE"})
    checks = checks_after(after, zero_metrics(), previous_of(MANIFEST), tables, attempts=2)
    assert "métricas de cada stream = filas nuevas del manifiesto" not in checks
    assert all(checks.values()), [name for name, ok in checks.items() if not ok]


def previous_of(manifest, run_id=1):
    tables, _, _ = bronze_for(manifest)
    return {
        "run": {"run_id": run_id},
        "expected_by_path": expected_rows(manifest, BY_PATH),
        "tables": tables,
    }


def checks_after(manifest, metrics, previous, tables=None, run_id=2, attempts=1):
    base_tables, file_rows, key_rows = bronze_for(manifest)
    differences = find_differences(manifest, file_rows, key_rows)
    return build_checks(
        manifest,
        tables or base_tables,
        file_rows,
        differences,
        run(run_id=run_id, metrics=metrics, attempts=attempts),
        previous,
    )


def zero_metrics():
    return {n: {"input_rows": 0} for n in ENDPOINTS}


def test_a_rerun_without_new_files_must_read_nothing():
    checks = checks_after(MANIFEST, zero_metrics(), previous_of(MANIFEST))
    assert all(checks.values()), [name for name, ok in checks.items() if not ok]


def test_a_rerun_that_reads_rows_the_manifest_did_not_add_fails():
    metrics = zero_metrics()
    metrics["laps"]["input_rows"] = 5
    checks = checks_after(MANIFEST, metrics, previous_of(MANIFEST))
    assert not checks["métricas de cada stream = filas nuevas del manifiesto"]


def test_the_same_run_twice_is_not_a_new_verification():
    checks = checks_after(MANIFEST, zero_metrics(), previous_of(MANIFEST, run_id=2))
    assert not checks["es una corrida distinta de la anterior"]


def test_a_load_after_a_backfill_must_read_exactly_what_the_manifest_added():
    after = dump_manifest([*BASE, entry("laps", 2, 5, "laps/2/part-run3")])
    metrics = zero_metrics()
    metrics["laps"]["input_rows"] = 5
    tables, _, _ = bronze_for(after)
    tables["laps"]["history"].append({"version": 1, "operation": "STREAMING UPDATE"})
    checks = checks_after(after, metrics, previous_of(MANIFEST), tables)
    assert all(checks.values()), [name for name, ok in checks.items() if not ok]


def test_a_backfill_that_the_job_did_not_load_is_detected():
    after = dump_manifest([*BASE, entry("laps", 2, 5, "laps/2/part-run3")])
    tables, _, _ = bronze_for(after)
    tables["laps"]["row_count"] -= 5  # Bronze quedó como antes
    checks = checks_after(after, zero_metrics(), previous_of(MANIFEST), tables)
    assert not checks["métricas de cada stream = filas nuevas del manifiesto"]
    assert not checks["conteos = anteriores + filas nuevas del manifiesto (CA-06)"]


def test_a_data_commit_in_a_table_without_new_rows_fails_but_maintenance_does_not():
    tables, _, _ = bronze_for(MANIFEST)
    tables["pit"]["history"].append({"version": 1, "operation": "OPTIMIZE"})
    checks = checks_after(MANIFEST, zero_metrics(), previous_of(MANIFEST), tables)
    assert checks["sin commit de datos nuevo en las tablas sin filas nuevas"]

    tables["pit"]["history"].append({"version": 2, "operation": "STREAMING UPDATE"})
    checks = checks_after(MANIFEST, zero_metrics(), previous_of(MANIFEST), tables)
    assert not checks["sin commit de datos nuevo en las tablas sin filas nuevas"]
