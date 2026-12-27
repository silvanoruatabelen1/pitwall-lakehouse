"""Controles del reporte de calidad: funciones puras sobre conteos y texto del manifiesto."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from ingestion.manifest import EXHAUSTED_REASON as INGESTION_EXHAUSTED_REASON
from pitwall import quality
from pitwall.quality import ERROR, INFO, WARNING, Control

BASE = "/Volumes/pitwall/raw/landing/openf1"


def path(endpoint: str, session: int | None, run: str = "r1", season: int = 2024) -> str:
    where = f"endpoint={endpoint}/season={season}"
    if session is not None:
        where += f"/session_key={session}"
    return f"{BASE}/{where}/part-{run}.json.gz"


def line(endpoint, session, status="SUCCEEDED", count=10, run="r1", reason=None, season=2024):
    has_file = status == "SUCCEEDED" and count > 0
    return json.dumps(
        {
            "season": season,
            "endpoint": endpoint,
            "session_key": session,
            "status": status,
            "record_count": count if status == "SUCCEEDED" else 0,
            "bytes": 1,
            "sha256": None,
            "path": path(endpoint, session, run, season) if has_file else None,
            "extracted_at": "2026-12-01T12:00:00+00:00",
            "api_url": "x",
            "run_id": run,
            "reason": reason,
        }
    )


def manifest(*lines: str) -> str:
    return "\n".join(lines) + "\n"


def by(controls, name, scope=None):
    found = [c for c in controls if c.control == name and (scope is None or c.scope == scope)]
    assert found, f"no hay control {name} {scope}"
    return found[0] if scope else found


def test_la_razon_de_plazo_agotado_es_la_del_extractor():
    assert quality.EXHAUSTED_REASON == INGESTION_EXHAUSTED_REASON


# --- Bronze contra el manifiesto ---------------------------------------------------------------
def test_bronze_igual_al_manifiesto_no_da_errores_ni_advertencias():
    text = manifest(line("laps", 1, count=5), line("laps", 2, count=7))
    rows = {path("laps", 1): 5, path("laps", 2): 7}
    controls = quality.bronze_vs_manifest(text, rows, set(rows))
    assert not quality.failures(controls) and not quality.warnings(controls)
    laps = by(controls, "bronze_igual_al_manifiesto", "laps")
    assert (laps.observed, laps.expected) == ("12", "12")


def test_un_archivo_con_otras_filas_es_error_y_se_nombra():
    text = manifest(line("laps", 1, count=5))
    controls = quality.bronze_vs_manifest(text, {path("laps", 1): 4}, {path("laps", 1)})
    [bad] = quality.failures(controls)
    assert bad.control == "bronze_igual_al_manifiesto" and bad.scope == "laps"
    assert path("laps", 1) in bad.detail


def test_un_archivo_del_manifiesto_ausente_en_bronze_es_error():
    controls = quality.bronze_vs_manifest(manifest(line("laps", 1, count=5)), {}, set())
    assert [c.scope for c in quality.failures(controls)] == ["laps"]


def test_huerfano_que_silver_usa_es_error_y_el_reemplazado_es_advertencia():
    text = manifest(line("laps", 1, count=5), line("laps", 2, count=5))
    used, replaced = path("laps", 1, "r9"), path("laps", 2, "r9")
    rows = {path("laps", 1): 5, path("laps", 2): 5, used: 3, replaced: 3}
    # El huérfano de la sesión 1 es el último archivo de su extracción; el de la 2 no.
    newest = {used, path("laps", 2)}
    controls = quality.bronze_vs_manifest(text, rows, newest)
    [error] = quality.failures(controls)
    assert error.control == "huerfano_usado_por_silver" and used in error.detail
    [warning] = quality.warnings(controls)
    assert warning.control == "huerfano_sin_uso" and replaced in warning.detail


def test_los_huerfanos_se_cuentan_por_endpoint():
    rows = {path("pit", 1, "x"): 2}
    controls = quality.bronze_vs_manifest(manifest(), rows, set())
    assert by(controls, "huerfano_sin_uso", "pit").observed == "1"
    assert by(controls, "huerfano_sin_uso", "laps").ok


# --- datos rescatados --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("rescued", "total", "error", "warning"),
    [(0, 100, False, False), (1, 100, False, True), (1, 101, False, True), (2, 100, True, True)],
)
def test_datos_rescatados_advierten_y_pasado_el_1pct_son_error(rescued, total, error, warning):
    controls = quality.rescued_data({"laps": (rescued, total)})
    assert bool(quality.failures(controls)) is error
    assert bool(quality.warnings(controls)) is warning


def test_datos_rescatados_sin_filas_no_divide_por_cero():
    controls = quality.rescued_data({"laps": (0, 0)})
    assert not quality.failures(controls) and not quality.warnings(controls)


# --- Silver ------------------------------------------------------------------------------------
def silver_report(**changes):
    base = {
        "bronze": 100,
        "silver": 80,
        "quarantine": 5,
        "latest_rows": 90,
        "null_key": 2,
        "orphan": 2,
        "conflicting": 1,
        "superseded": 3,
        "exact_duplicates": 2,
    }
    return {"laps": base | changes}


def test_la_identidad_de_bronze_cierra_con_descartes_explicitos():
    controls = quality.silver_destinations(silver_report())
    assert not quality.failures(controls)
    identity = by(controls, "bronze_igual_a_silver_mas_cuarentena_mas_descartes")[0]
    # 10 de extracciones reemplazadas + 3 por clave + 2 copias idénticas + 80 + 5
    assert identity.observed == "100" and "15" not in identity.observed
    assert "10 de extracciones reemplazadas" in identity.detail


def test_una_fila_que_no_tiene_destino_rompe_la_identidad():
    controls = quality.silver_destinations(silver_report(silver=79))
    names = {c.control for c in quality.failures(controls)}
    assert "bronze_igual_a_silver_mas_cuarentena_mas_descartes" in names


def test_silver_distinto_del_calculo_independiente_es_error_aunque_cierre_la_identidad():
    # Una fila pasó de Silver a cuarentena: la suma sigue cerrando, el destino es otro.
    controls = quality.silver_destinations(silver_report(silver=79, quarantine=6))
    [bad] = quality.failures(controls)
    assert bad.control == "silver_y_cuarentena_iguales_al_calculo_independiente"


def test_claves_repetidas_o_nulas_son_error():
    ok = quality.unique_keys("silver", {"laps": (0, 0)})
    bad = quality.unique_keys("gold", {"fct_pit_loss": (1, 0), "dim_circuit": (0, 2)})
    assert not quality.failures(ok)
    assert {c.scope for c in quality.failures(bad)} == {"fct_pit_loss", "dim_circuit"}


def test_las_expectativas_son_advertencia_nunca_error():
    rows = [
        {"t": "pitwall.silver.laps", "expectation": "DQ-03", "failed": 186, "total": 52894},
        {"t": "pitwall.silver.stints", "expectation": "DQ-04", "failed": 0, "total": 2627},
    ]
    controls = quality.expectations(rows)
    assert not quality.failures(controls)
    [warn] = quality.warnings(controls)
    assert warn.control == "DQ-03" and warn.observed == "186"
    assert warn.severity == WARNING


# --- manifiesto --------------------------------------------------------------------------------
def test_pares_failed_empty_y_plazo_agotado_se_separan():
    text = manifest(
        line("laps", 1, "FAILED", reason="HTTP 500"),
        line("stints", 2, "FAILED", reason=quality.EXHAUSTED_REASON),
        line("pit", 3, "EMPTY"),
        line("drivers", 4),
        # Un par que falló y se recuperó ya no cuenta: manda la última línea.
        line("weather", 5, "FAILED", reason="timeout"),
        line("weather", 5, run="r2"),
    )
    states = quality.pair_states(text)
    assert [k[0] for k in states["failed"]] == ["laps"]
    assert [k[0] for k in states["exhausted"]] == ["stints"]
    assert [k[0] for k in states["empty"]] == ["pit"]
    controls = quality.manifest_pairs(text)
    assert not quality.failures(controls)
    assert len(quality.warnings(controls)) == 3


def test_manifiesto_limpio_no_advierte():
    assert not quality.warnings(quality.manifest_pairs(manifest(line("laps", 1))))


def test_reextraccion_vacia_se_detecta_con_200_vacio_y_con_404_pero_no_sin_filas_previas():
    text = manifest(
        line("laps", 1, count=5),
        line("laps", 1, count=0, run="r2"),  # 200 con lista vacía tras tener filas
        line("pit", 2, count=4),
        line("pit", 2, "EMPTY", run="r2"),  # 404 tras tener filas
        line("stints", 3, count=0),  # siempre estuvo vacío: no hay filas viejas
        line("weather", 4, count=6),
        line("weather", 4, count=6, run="r2"),  # volvió a traer filas
    )
    assert quality.emptied_keys(text) == [("laps", 2024, 1), ("pit", 2024, 2)]


def test_reextraccion_vacia_con_filas_en_silver_advierte_nombrando_la_sesion():
    text = manifest(line("laps", 1, count=5), line("laps", 1, count=0, run="r2"))
    controls = quality.empty_reextractions(text, {("laps", 2024, 1): 5})
    [warn] = quality.warnings(controls)
    assert warn.scope == "laps/2024/session_key=1" and warn.observed == "5"
    assert not quality.failures(controls)


def test_reextraccion_vacia_sin_filas_en_silver_no_advierte_y_sin_casos_deja_una_fila_ok():
    text = manifest(line("laps", 1, count=5), line("laps", 1, count=0, run="r2"))
    assert not quality.warnings(quality.empty_reextractions(text, {("laps", 2024, 1): 0}))
    [only] = quality.empty_reextractions(manifest(line("laps", 1)), {})
    assert only.ok and only.scope == "todas"


def test_un_par_que_no_se_pudo_mirar_se_informa_y_no_se_da_por_bueno():
    text = manifest(line("laps", 1, count=5), line("laps", 1, count=0, run="r2"))
    [warn] = quality.warnings(quality.empty_reextractions(text, {}, missing=[("laps", 2024, 1)]))
    assert warn.observed == "sin verificar"


# --- Gold --------------------------------------------------------------------------------------
def test_gold_advierte_si_una_tabla_tiene_menos_filas_que_la_corrida_anterior():
    controls = quality.gold_counts(
        {"fct_pit_loss": 1646, "dim_circuit": 24}, {"fct_pit_loss": 1700}
    )
    [warn] = quality.warnings(controls)
    assert warn.scope == "fct_pit_loss" and warn.expected == ">= 1700"
    info = [c for c in controls if c.severity == INFO]
    assert {c.scope for c in info} == {"fct_pit_loss", "dim_circuit"}


def test_gold_sin_corrida_anterior_no_advierte():
    assert not quality.warnings(quality.gold_counts({"dim_circuit": 24}, None))
    assert not quality.warnings(quality.gold_counts({"dim_circuit": 24}, {"dim_circuit": 24}))


# --- Silver contra Gold, cuarentena y vueltas limpias -------------------------------------------
RECONCILED = {
    "stops": 1646,
    "stops_missing": 0,
    "stops_repeated": 0,
    "races": 48,
    "races_without_coverage": 0,
    "races_with_laps": 48,
    "races_without_clean_laps": 0,
}


def test_silver_y_gold_que_cierran_dan_tres_controles_en_verde_y_todos_son_error():
    controls = quality.silver_to_gold(RECONCILED)
    assert [c.control for c in controls] == [
        "paradas_de_silver_una_vez_en_gold",
        "carreras_en_la_cobertura",
        "carreras_con_vueltas_limpias",
    ]
    assert all(c.ok and c.severity == ERROR for c in controls)
    assert "1646 paradas de Silver" in controls[0].detail


@pytest.mark.parametrize(
    ("field", "value", "failing"),
    [
        ("stops_missing", 1, "paradas_de_silver_una_vez_en_gold"),
        ("stops_repeated", 2, "paradas_de_silver_una_vez_en_gold"),
        ("races_without_coverage", 1, "carreras_en_la_cobertura"),
        ("races_without_clean_laps", 3, "carreras_con_vueltas_limpias"),
    ],
)
def test_cada_perdida_entre_silver_y_gold_es_un_error_con_su_nombre(field, value, failing):
    controls = quality.silver_to_gold({**RECONCILED, field: value})
    assert [c.control for c in quality.failures(controls)] == [failing]


def test_las_vueltas_limpias_son_un_dato_por_carrera_sin_umbral():
    rows = [
        {"session_key": 9, "silver_laps": 1000, "clean_laps": 870},
        {"session_key": 3, "silver_laps": 0, "clean_laps": 0},
        {"session_key": 5, "silver_laps": 3, "clean_laps": 1},
    ]
    controls = quality.clean_lap_share(rows)
    assert [c.scope for c in controls] == ["session_key=3", "session_key=5", "session_key=9"]
    assert [c.observed for c in controls] == ["sin vueltas", "33.3", "87.0"]
    assert all(c.severity == INFO and c.ok for c in controls)  # nunca falla, ni siquiera con 33 %
    assert controls[2].detail == "870 de 1000 vueltas de Silver"


def test_la_cuarentena_avisa_por_tabla_y_regla_y_una_tabla_sin_filas_queda_en_verde():
    rows = [
        {"t": "laps", "rule": "DQ-06", "n": "60"},
        {"t": "laps", "rule": "DQ-01", "n": "2"},
    ]
    controls = quality.quarantine_rows(["drivers", "laps"], rows)
    assert [(c.scope, c.observed, c.ok) for c in controls] == [
        ("drivers", "0", True),
        ("laps/DQ-01", "2", False),
        ("laps/DQ-06", "60", False),
    ]
    assert all(c.severity == WARNING and c.control == "cuarentena_con_filas" for c in controls)
    assert quality.failures(controls) == []  # advertencia: no frena la tarea
    assert len(quality.warnings(controls)) == 2


def test_la_baja_de_filas_de_gold_avisa_una_sola_vez():
    first = quality.gold_counts({"t": 90}, {"t": 100})
    drop = next(c for c in first if c.control == "gold_sin_caida_de_filas")
    assert not drop.ok and "una sola vez" in drop.detail
    # La corrida siguiente compara contra el valor ya bajo: la causa sigue y el aviso no.
    second = quality.gold_counts({"t": 90}, {"t": 90})
    assert quality.warnings(second) == []


# --- salida ------------------------------------------------------------------------------------
def test_insert_escapa_comillas_y_barras_y_lleva_una_fila_por_control():
    controls = [
        Control("c1", "gold", "t", ERROR, False, "1", "0", "it's a \\ path"),
        Control("c2", "gold", "t", INFO, True, "2", ""),
    ]
    sql = quality.insert_sql(
        "pitwall.quality.run_report", "run-1", datetime(2026, 12, 27, 3, 4, 5, tzinfo=UTC), controls
    )
    assert sql.startswith("INSERT INTO pitwall.quality.run_report (run_id, run_ts, control,")
    assert "TIMESTAMP '2026-12-27 03:04:05+00:00'" in sql
    assert "'it\\'s a \\\\ path'" in sql
    assert sql.count("TIMESTAMP '") == 2
    assert "'fail'" in sql and "'ok'" in sql


def test_un_repair_run_reemplaza_sus_filas_y_no_se_toma_como_su_propia_corrida_anterior():
    report = "pitwall.quality.run_report"
    # El DELETE es de la corrida actual y escapa su identificador como el INSERT.
    assert quality.delete_run_sql(report, "42") == f"DELETE FROM {report} WHERE run_id = '42'"
    assert r"run_id = 'a\'b'" in quality.delete_run_sql(report, "a'b")
    # "La anterior" se busca entre las corridas que NO son la actual.
    previous = quality.previous_gold_sql(report, "42")
    assert f"FROM {report} WHERE run_id <> '42'" in previous


def test_el_resumen_lista_errores_y_advertencias():
    controls = [
        Control("a", "bronze", "laps", ERROR, False, "1", "0"),
        Control("b", "silver", "laps", WARNING, False, "3", "0", "detalle"),
        Control("c", "gold", "t", INFO, True, "2", ""),
    ]
    text = quality.summary(controls)
    assert text.splitlines()[0] == "3 controles: 1 errores, 1 advertencias"
    assert "ERROR       bronze/laps a" in text and "ADVERTENCIA silver/laps b" in text


def test_el_ddl_del_reporte_tiene_las_columnas_del_insert_en_el_mismo_orden():
    ddl = quality.REPORT_DDL.format(table="t")
    declared = [part.split()[0] for part in ddl.split("(", 1)[1].rstrip(")").split(",")]
    assert tuple(declared) == quality.REPORT_COLUMNS
