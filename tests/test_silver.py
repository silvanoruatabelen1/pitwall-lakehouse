"""Silver con Spark local y datos sintéticos: sin Databricks, red ni tablas reales."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import pytest

from pitwall.bronze import ENDPOINTS

pytest.importorskip("pyspark")  # el job `quality` del CI no instala PySpark

from pitwall import silver as silver_module  # noqa: E402
from pitwall.silver import (  # noqa: E402
    BY_NAME,
    PIT_COVERAGE_RULE,
    SPECS,
    blocking_expectations,
    checked_frame,
    extraction_summary,
    latest_extraction,
    pit_coverage_frame,
    quarantine_frame,
    quarantine_tolerance_rule,
    silver_frame,
)
from tests.spark_support import T0, bronze, keys_df, values_df  # noqa: E402

pytestmark = pytest.mark.spark


def lap(number, driver=1, session=1, **extra):
    return {
        "session_key": session,
        "driver_number": driver,
        "lap_number": number,
        "lap_duration": 90.0,
        "is_pit_out_lap": False,
        **extra,
    }


@pytest.fixture
def refs(spark):
    return {
        "sessions": keys_df(spark, "session_key BIGINT", (1,), (2,)),
        "drivers": keys_df(
            spark, "session_key BIGINT, driver_number BIGINT", (1, 1), (1, 2), (2, 1)
        ),
    }


def rows(df):
    return [row.asDict() for row in df.collect()]


def lap_keys(df):
    return sorted((r["session_key"], r["driver_number"], r["lap_number"]) for r in rows(df))


def split(checked):
    """Cuántas filas fueron a Silver, a cuarentena y descartadas por reemplazo."""
    return Counter(r["_disposition"] for r in rows(checked))


def aliases(spec):
    return [column.rsplit(" AS ", 1)[-1] for column in spec.columns]


# --- diseño -----------------------------------------------------------------------------------


def test_cada_endpoint_de_bronze_tiene_su_tabla_silver():
    assert sorted(spec.source for spec in SPECS) == sorted(ENDPOINTS)
    assert len({spec.name for spec in SPECS}) == len(SPECS)


def test_las_claves_son_columnas_de_su_tabla():
    for spec in SPECS:
        assert set(spec.keys) <= set(aliases(spec)), spec.name


def test_drivers_sin_country_code_y_pit_sin_pit_duration():
    assert "country_code" not in aliases(BY_NAME["drivers"])
    assert "pit_duration" not in aliases(BY_NAME["pit_stops"])


def test_las_reglas_de_referencia_son_las_de_la_spec():
    assert "DQ-06_integridad_referencial" in blocking_expectations(BY_NAME["laps"])
    assert "DQ-06_integridad_referencial" not in blocking_expectations(BY_NAME["weather"])


# --- última extracción ------------------------------------------------------------------------


def test_una_reextraccion_reemplaza_a_la_anterior_y_no_deja_filas_borradas(spark, refs):
    # r1 trajo tres vueltas; en r2 la fuente ya no entrega la tercera.
    source = bronze(
        spark,
        "laps",
        lap(1, _run="r1"),
        lap(2, _run="r1"),
        lap(3, _run="r1"),
        lap(1, _run="r2"),
        lap(2, _run="r2"),
    )
    checked = checked_frame(source, BY_NAME["laps"], refs)
    assert lap_keys(silver_frame(checked, BY_NAME["laps"])) == [(1, 1, 1), (1, 1, 2)]
    assert all(r["_source_file"].endswith("part-r2.json.gz") for r in rows(checked))
    assert latest_extraction(source).count() == 2  # 5 en Bronze - 3 de la extracción reemplazada


def test_la_extraccion_se_decide_por_sesion_y_no_entre_sesiones(spark, refs):
    source = bronze(
        spark,
        "laps",
        lap(1, session=1, _run="r1"),
        lap(1, session=2, _run="r5"),  # otra sesión, archivo más nuevo: no reemplaza a la 1
    )
    checked = checked_frame(source, BY_NAME["laps"], refs)
    assert lap_keys(silver_frame(checked, BY_NAME["laps"])) == [(1, 1, 1), (2, 1, 1)]


def test_ante_igual_instante_gana_el_archivo_de_nombre_mayor(spark, refs):
    same = datetime(2026, 12, 2, tzinfo=UTC)
    source = bronze(
        spark,
        "laps",
        lap(1, _run="a", _mtime=same, lap_duration=80.0),
        lap(1, _run="b", _mtime=same, lap_duration=81.0),
    )
    silver = rows(silver_frame(checked_frame(source, BY_NAME["laps"], refs), BY_NAME["laps"]))
    assert [r["lap_duration"] for r in silver] == [81.0]


def test_los_catalogos_se_reemplazan_por_temporada(spark):
    spec = BY_NAME["meetings"]
    source = bronze(
        spark,
        "meetings",
        {"meeting_key": 10, "season": 2024, "_run": "r1"},
        {"meeting_key": 11, "season": 2024, "_run": "r1"},
        {"meeting_key": 10, "season": 2024, "_run": "r2"},  # 11 ya no está en la fuente
        {"meeting_key": 20, "season": 2025, "_run": "r1"},  # otra temporada: se conserva
    )
    silver = rows(silver_frame(checked_frame(source, spec), spec))
    assert sorted(r["meeting_key"] for r in silver) == [10, 20]


# --- reglas bloqueantes -----------------------------------------------------------------------


def test_clave_nula_va_a_cuarentena_con_dq01_y_no_a_silver(spark, refs):
    source = bronze(spark, "laps", lap(1), lap(None), lap(3, driver=None))
    spec = BY_NAME["laps"]
    checked = checked_frame(source, spec, refs)
    assert lap_keys(silver_frame(checked, spec)) == [(1, 1, 1)]
    quarantine = rows(quarantine_frame(checked))
    assert sorted(tuple(r["_failed_rules"]) for r in quarantine) == [("DQ-01",), ("DQ-01",)]


def test_una_fila_con_session_key_nulo_en_el_contenido_igual_se_evalua(spark, refs):
    # El archivo está en session_key=1 (ruta) pero la fila no trae session_key: no se pierde.
    source = bronze(spark, "laps", lap(1, session=None, _path_session=1))
    checked = checked_frame(source, BY_NAME["laps"], refs)
    assert [r["_failed_rules"] for r in rows(checked)] == [["DQ-01"]]  # y no también DQ-06


def test_huerfana_sin_piloto_o_sin_sesion_va_a_cuarentena_con_dq06(spark, refs):
    source = bronze(
        spark,
        "laps",
        lap(1, driver=1),  # válida
        lap(2, driver=99),  # el piloto no está en drivers
        lap(3, session=77, driver=1),  # la sesión no está en sessions
        lap(4, session=77, driver=99),  # ninguna de las dos: una sola marca
    )
    spec = BY_NAME["laps"]
    checked = checked_frame(source, spec, refs)
    assert lap_keys(silver_frame(checked, spec)) == [(1, 1, 1)]
    assert [r["_failed_rules"] for r in rows(quarantine_frame(checked))] == [["DQ-06"]] * 3


def test_repetida_dentro_del_archivo_va_entera_a_cuarentena(spark, refs):
    source = bronze(spark, "laps", lap(1, lap_duration=80.0), lap(1, lap_duration=81.0), lap(2))
    spec = BY_NAME["laps"]
    checked = checked_frame(source, spec, refs)
    assert lap_keys(silver_frame(checked, spec)) == [(1, 1, 2)]
    quarantine = rows(quarantine_frame(checked))
    assert sorted(r["lap_duration"] for r in quarantine) == [80.0, 81.0]
    assert all(r["_failed_rules"] == ["DQ-02"] for r in quarantine)


def test_clave_repetida_entre_archivos_gana_el_mas_reciente_y_se_cuenta_el_descarte(spark, refs):
    # Dos archivos de rutas distintas (no se reemplazan entre sí) con la misma clave de contenido.
    source = bronze(
        spark,
        "laps",
        lap(1, _run="r1", _path_session=1, lap_duration=80.0),
        lap(1, _run="r2", _path_session=2, lap_duration=81.0),
    )
    spec = BY_NAME["laps"]
    checked = checked_frame(source, spec, refs)
    assert [r["lap_duration"] for r in rows(silver_frame(checked, spec))] == [81.0]
    assert split(checked) == {"valid": 1, "superseded": 1}


def test_toda_fila_de_la_ultima_extraccion_tiene_exactamente_un_destino(spark, refs):
    source = bronze(
        spark,
        "laps",
        lap(1),
        lap(2),
        lap(2),  # copia idéntica: se colapsa
        lap(None),  # clave nula
        lap(4, driver=99),  # huérfana
        lap(5, _run="r0"),  # extracción reemplazada
    )
    spec = BY_NAME["laps"]
    checked = checked_frame(source, spec, refs)
    silver, quarantine = silver_frame(checked, spec), quarantine_frame(checked)
    assert latest_extraction(source).count() == 5
    counts = split(checked)
    assert sum(counts.values()) == 5  # ninguna fila queda sin destino
    assert (silver.count(), quarantine.count(), counts["duplicate"]) == (2, 2, 1)


def test_race_control_clave_por_hash_del_mensaje(spark):
    spec = BY_NAME["race_control"]
    when = "2024-03-02T15:00:00+00:00"
    base = {"session_key": 1, "date": when}
    source = bronze(
        spark,
        "race_control",
        {**base, "message": "YELLOW IN TRACK SECTOR 3"},
        {**base, "message": "CAR 1 (VER) 'S TIME DELETED"},  # mismo instante, otro mensaje: válida
        {**base, "message": None},  # mensaje nulo: DQ-01
        {**base, "date": "2024-03-02T15:01:00+00:00", "message": "SC"},
        {**base, "date": "2024-03-02T15:01:00+00:00", "message": "SC"},  # idéntica: se colapsa
        {**base, "date": "2024-03-02T15:02:00+00:00", "message": "RED", "category": "Flag"},
        {**base, "date": "2024-03-02T15:02:00+00:00", "message": "RED", "category": "Other"},
    )
    checked = checked_frame(source, spec)
    assert len(rows(silver_frame(checked, spec))) == 3  # 2 mensajes del mismo instante y SC
    quarantine = rows(quarantine_frame(checked))
    assert sorted(tuple(r["_failed_rules"]) for r in quarantine) == [
        ("DQ-01",),
        ("DQ-02",),  # RED con contenido distinto: no hay forma objetiva de elegir
        ("DQ-02",),
    ]
    assert split(checked)["duplicate"] == 1
    assert all(len(r["message_hash"]) == 64 for r in rows(silver_frame(checked, spec)))


def test_fecha_que_no_parsea_en_la_clave_va_a_cuarentena(spark):
    spec = BY_NAME["weather"]
    source = bronze(
        spark,
        "weather",
        {"session_key": 1, "date": "2024-03-02T15:00:00+00:00", "rainfall": 0},
        {"session_key": 1, "date": "no es una fecha", "rainfall": 0},
    )
    checked = checked_frame(source, spec)
    assert split(checked) == {"valid": 1, "quarantine": 1}
    assert [r["_failed_rules"] for r in rows(quarantine_frame(checked))] == [["DQ-01"]]


# --- tipos y linaje ---------------------------------------------------------------------------


def test_tipos_de_silver_y_linaje_completo(spark):
    spec = BY_NAME["weather"]
    source = bronze(
        spark,
        "weather",
        {
            "session_key": 1,
            "date": "2024-03-02T15:00:00+00:00",
            "rainfall": 1,
            "air_temperature": 20.5,
        },
        {"session_key": 1, "date": "2024-03-02T15:01:00+00:00", "rainfall": 0},
        {"session_key": 1, "date": "2024-03-02T15:02:00+00:00", "rainfall": 7},  # valor imposible
    )
    silver = silver_frame(checked_frame(source, spec), spec)
    types = dict(silver.dtypes)
    assert types["date"] == "timestamp"
    assert types["rainfall"] == "boolean"
    by_date = {r["date"].minute: r["rainfall"] for r in rows(silver)}
    assert by_date == {0: True, 1: False, 2: None}  # el 7 no se hace pasar por verdadero
    for column in ("_source_file", "_ingested_at", "_file_modified_at", "_processed_at"):
        assert silver.where(f"{column} IS NULL").count() == 0
    assert "_failed_rules" not in silver.columns and "_disposition" not in silver.columns


def test_la_cuarentena_guarda_las_reglas_y_el_linaje(spark, refs):
    source = bronze(spark, "laps", lap(None))
    quarantine = quarantine_frame(checked_frame(source, BY_NAME["laps"], refs))
    assert "_failed_rules" in quarantine.columns
    assert quarantine.where("_source_file IS NULL OR _processed_at IS NULL").count() == 0


# --- advertencias -----------------------------------------------------------------------------


def test_las_advertencias_se_conservan_en_silver(spark, refs):
    laps = bronze(spark, "laps", lap(1, lap_duration=250.0), lap(2, lap_duration=None))
    silver = silver_frame(checked_frame(laps, BY_NAME["laps"], refs), BY_NAME["laps"])
    assert silver.count() == 2  # DQ-03 avisa, no descarta
    stints = bronze(
        spark,
        "stints",
        {"session_key": 1, "driver_number": 1, "stint_number": 1, "compound": "UNKNOWN"},
    )
    assert silver_frame(checked_frame(stints, BY_NAME["stints"]), BY_NAME["stints"]).count() == 1


def test_solapamiento_de_stints_ignora_los_rangos_vacios(spark):
    def stint(number, start, end, driver=1):
        return {
            "session_key": 1,
            "driver_number": driver,
            "stint_number": number,
            "lap_start": start,
            "lap_end": end,
        }

    source = bronze(
        spark,
        "stints",
        stint(1, 1, 10),
        stint(2, 10, 20),  # empieza en la última vuelta del anterior: solapa
        stint(3, 21, 20),  # rango vacío (lap_end < lap_start): no es solapamiento
        stint(4, 21, 30),  # el vacío no cuenta como anterior; el 2 terminó en 20: sin solapar
        stint(1, 1, 5, driver=2),
        stint(2, 6, 12, driver=2),  # sin solapar
    )
    spec = BY_NAME["stints"]
    silver = rows(silver_frame(checked_frame(source, spec), spec))
    flags = {(r["driver_number"], r["stint_number"]): r["overlaps_previous_stint"] for r in silver}
    assert flags == {
        (1, 1): False,
        (1, 2): True,
        (1, 3): False,
        (1, 4): False,
        (2, 1): False,
        (2, 2): False,
    }


def test_cobertura_de_pit_marca_las_sesiones_con_salidas_y_sin_paradas(spark, refs):
    laps = values_df(
        spark, [(1, True), (1, False), (2, True)], "session_key BIGINT, is_pit_out_lap BOOLEAN"
    )
    pit = values_df(spark, [(1, 1)], "session_key BIGINT, driver_number BIGINT")
    sessions = values_df(
        spark,
        [(1, 2024, "Sakhir"), (2, 2024, "Melbourne")],
        "session_key BIGINT, year BIGINT, circuit_short_name STRING",
    )
    coverage = {r["session_key"]: r for r in rows(pit_coverage_frame(laps, pit, sessions))}
    assert (coverage[1]["pit_out_laps"], coverage[1]["pit_rows"]) == (1, 1)
    assert (coverage[2]["pit_out_laps"], coverage[2]["pit_rows"]) == (1, 0)
    name, constraint = PIT_COVERAGE_RULE
    failing = pit_coverage_frame(laps, pit, sessions).where(f"NOT ({constraint})")
    assert [r["session_key"] for r in rows(failing)] == [2]
    assert name.startswith("DQ-07")


# --- duplicados exactos, recarga de Bronze y referencias ---------------------------------------


def test_copias_identicas_en_el_archivo_se_colapsan_y_se_cuentan(spark, refs):
    source = bronze(spark, "laps", lap(1), lap(1), lap(1))
    spec = BY_NAME["laps"]
    checked = checked_frame(source, spec, refs)
    assert split(checked) == {"valid": 1, "duplicate": 2}
    assert silver_frame(checked, spec).count() == 1
    assert quarantine_frame(checked).count() == 0


def test_recargar_bronze_no_cambia_silver(spark, refs):
    # Si se pierde el checkpoint de Auto Loader, los mismos archivos entran otra vez con otra
    # hora de carga: Silver debe quedar igual y no mandar la tabla entera a cuarentena.
    original = [lap(1), lap(2), lap(3, driver=99), lap(None)]
    reloaded = [{**r, "_ingested": T0.replace(day=9)} for r in original]
    spec = BY_NAME["laps"]

    def silver_of(*records):
        checked = checked_frame(bronze(spark, "laps", *records), spec, refs)
        return lap_keys(silver_frame(checked, spec)), {
            str((r["lap_number"], r["_failed_rules"])) for r in rows(quarantine_frame(checked))
        }

    assert silver_of(*original) == silver_of(*original, *reloaded)


def test_un_piloto_en_cuarentena_no_deja_huerfanas_a_sus_vueltas(spark, refs):
    # El piloto 1 de la sesión 1 llega dos veces con datos distintos: cuarentena por DQ-02.
    drivers = bronze(
        spark,
        "drivers",
        {"session_key": 1, "driver_number": 1, "team_name": "A"},
        {"session_key": 1, "driver_number": 1, "team_name": "B"},
    )
    checked_drivers = checked_frame(drivers, BY_NAME["drivers"])
    assert silver_frame(checked_drivers, BY_NAME["drivers"]).count() == 0
    spec = BY_NAME["laps"]
    laps = bronze(spark, "laps", lap(1), lap(2))
    references = {"sessions": refs["sessions"], "drivers": checked_drivers}
    checked = checked_frame(laps, spec, references)
    assert lap_keys(silver_frame(checked, spec)) == [(1, 1, 1), (1, 1, 2)]  # no hay cascada


def test_la_cuarentena_conserva_lo_rescatado_por_auto_loader(spark, refs):
    source = bronze(spark, "laps", lap(None, _rescued_data='{"lap_duration":"x"}'))
    quarantine = rows(quarantine_frame(checked_frame(source, BY_NAME["laps"], refs)))
    assert quarantine[0]["_rescued_data"] == '{"lap_duration":"x"}'


def test_resumen_de_extracciones_cuenta_lo_reemplazado(spark):
    source = bronze(
        spark,
        "laps",
        lap(1, _run="r1"),
        lap(2, _run="r1"),
        lap(1, _run="r2"),
        lap(1, session=2, _run="r1"),
    )
    row = extraction_summary("laps", source).collect()[0].asDict()
    assert row == {
        "silver_table": "laps",
        "bronze_rows": 4,
        "latest_rows": 2,
        "files": 3,
        "latest_files": 2,
        "replaced_rows": 2,
    }


# --- las restricciones de las expectativas, evaluadas -----------------------------------------


def violations(df, constraint):
    """Filas que no cumplen una restricción, tratando el nulo como incumplimiento."""
    return df.where(f"NOT coalesce(({constraint}), false)").count()


def test_las_expectativas_de_las_reglas_bloqueantes_cuentan_lo_que_dicen(spark, refs):
    spec = BY_NAME["laps"]
    source = bronze(
        spark,
        "laps",
        lap(1),
        lap(None),  # DQ-01
        lap(4, driver=99),  # DQ-06
        lap(2),
        lap(2),  # copia idéntica
        lap(3, lap_duration=80.0),
        lap(3, lap_duration=81.0),  # conflicto: DQ-02 las dos
        lap(6, _run="r1", _path_session=1),
        lap(6, _run="r2", _path_session=2),  # reemplazada por otro archivo
        lap(7, _rescued_data='{"lap_duration":"x"}'),
    )
    checked = checked_frame(source, spec, refs)
    expected = {
        "DQ-01_clave_no_nula": 1,
        "DQ-02_sin_clave_conflictiva_en_archivo": 2,
        "DQ-02_sin_duplicado_exacto": 1,
        "DQ-02_no_reemplazada_por_otro_archivo": 1,
        "sin_datos_rescatados": 1,
        "DQ-06_integridad_referencial": 1,
    }
    assert {n: violations(checked, c) for n, c in blocking_expectations(spec).items()} == expected


def test_las_advertencias_cuentan_lo_que_dicen(spark, refs):
    warnings = {name: constraint for name, constraint in BY_NAME["laps"].warnings}
    laps = bronze(
        spark,
        "laps",
        lap(1, lap_duration=90.0),
        lap(2, lap_duration=250.0),  # fuera de rango
        lap(3, lap_duration=30.0),  # fuera de rango
        lap(4, lap_duration=None),  # nulo
    )
    silver = silver_frame(checked_frame(laps, BY_NAME["laps"], refs), BY_NAME["laps"])
    assert violations(silver, warnings["DQ-03_lap_duration_plausible"]) == 3

    spec = BY_NAME["stints"]
    stints = bronze(
        spark,
        "stints",
        *[
            {"session_key": 1, "driver_number": 1, "stint_number": n, "compound": c}
            for n, c in enumerate(["SOFT", "UNKNOWN", None], start=1)
        ],
    )
    silver = silver_frame(checked_frame(stints, spec), spec)
    assert violations(silver, dict(spec.warnings)["DQ-04_compound_conocido"]) == 2


def test_las_tres_advertencias_de_dq05_miden_cosas_distintas(spark):
    def stint(number, start, end):
        return {
            "session_key": 1,
            "driver_number": 1,
            "stint_number": number,
            "lap_start": start,
            "lap_end": end,
        }

    spec = BY_NAME["stints"]
    source = bronze(
        spark,
        "stints",
        stint(1, 1, 10),
        stint(2, 10, 20),  # solapa con el 1
        stint(3, 21, 20),  # rango vacío
        stint(4, 30, 25),  # rango invertido
        stint(5, None, None),  # sin límites
    )
    silver = silver_frame(checked_frame(source, spec), spec)
    rules = dict(spec.warnings)
    assert violations(silver, rules["DQ-05_stints_sin_solapamiento"]) == 1
    assert violations(silver, rules["DQ-05_limites_de_vueltas_no_nulos"]) == 1
    assert violations(silver, rules["DQ-05_rango_de_vueltas_no_vacio"]) == 3  # 3, 4 y 5 (nulo)


# --- la clave de cada tabla Silver es única -----------------------------------------------------

WHEN = "2024-03-02T15:00:00+00:00"
SAMPLES = {
    "meetings": {"meeting_key": 1},
    "sessions": {"session_key": 1, "meeting_key": 1},
    "drivers": {"session_key": 1, "driver_number": 1},
    "laps": lap(1),
    "stints": {"session_key": 1, "driver_number": 1, "stint_number": 1},
    "pit": {"session_key": 1, "driver_number": 1, "lap_number": 1, "date": WHEN},
    "race_control": {"session_key": 1, "date": WHEN, "message": "X"},
    "weather": {"session_key": 1, "date": WHEN},
}


@pytest.mark.parametrize("spec", SPECS, ids=lambda spec: spec.name)
def test_silver_no_repite_la_clave_y_cada_fila_tiene_destino(spark, refs, spec):
    record = SAMPLES[spec.source]
    source = bronze(
        spark,
        spec.source,
        {**record, "_run": "r1"},  # extracción reemplazada
        {**record, "_run": "r2"},
        {**record, "_run": "r2"},  # copia idéntica
    )
    checked = checked_frame(source, spec, refs)
    silver = silver_frame(checked, spec)
    keys = silver.select(*spec.keys)
    assert (silver.count(), keys.distinct().count()) == (1, 1)
    assert sum(split(checked).values()) == latest_extraction(source).count() == 2


# --- tolerancia de cuarentena ---------------------------------------------------------------------


def checked_with_bad_rows(spark, refs, bad, total=100):
    """`total` vueltas de las que `bad` tienen la clave nula (DQ-01)."""
    records = [lap(n) for n in range(1, total - bad + 1)] + [lap(None) for _ in range(bad)]
    return checked_frame(bronze(spark, "laps", *records), BY_NAME["laps"], refs)


def test_el_umbral_es_una_constante_y_la_regla_la_usa(monkeypatch):
    assert silver_module.QUARANTINE_TOLERANCE == 0.01
    assert "0.01" in quarantine_tolerance_rule()[1]
    monkeypatch.setattr(silver_module, "QUARANTINE_TOLERANCE", 0.25)
    assert "0.25" in quarantine_tolerance_rule()[1]


def test_spec_003_dice_el_mismo_umbral_que_el_codigo():
    spec = Path(__file__).parent.parent / "docs" / "specs" / "SPEC-003-modelo-datos.md"
    percent = f"{silver_module.QUARANTINE_TOLERANCE * 100:g} %"
    assert f"más del {percent} de las filas" in spec.read_text(encoding="utf-8")


def test_la_cuarentena_dentro_del_umbral_no_hace_fallar_la_actualizacion(spark, refs):
    name, constraint = quarantine_tolerance_rule()
    assert name.startswith("DQ_tolerancia")
    assert violations(checked_with_bad_rows(spark, refs, bad=0), constraint) == 0
    # 1 de 100 es exactamente el 1 %: se tolera (la regla es «no más de»).
    assert violations(checked_with_bad_rows(spark, refs, bad=1), constraint) == 0


def test_la_cuarentena_sobre_el_umbral_hace_fallar_a_toda_la_tabla(spark, refs):
    _, constraint = quarantine_tolerance_rule()
    checked = checked_with_bad_rows(spark, refs, bad=2)  # 2 %: se pasa
    assert violations(checked, constraint) == 100  # todas las filas incumplen: falla la tabla


def test_las_advertencias_no_cuentan_para_la_tolerancia(spark, refs):
    # 50 vueltas con lap_duration fuera de rango (DQ-03) y ninguna violación bloqueante.
    records = [lap(n, lap_duration=250.0) for n in range(1, 51)]
    checked = checked_frame(bronze(spark, "laps", *records), BY_NAME["laps"], refs)
    assert violations(checked, quarantine_tolerance_rule()[1]) == 0


def test_las_columnas_de_la_tolerancia_no_llegan_a_silver_ni_a_cuarentena(spark, refs):
    checked = checked_with_bad_rows(spark, refs, bad=1, total=5)
    spec = BY_NAME["laps"]
    for frame in (silver_frame(checked, spec), quarantine_frame(checked)):
        assert not {"_total_rows", "_quarantined_rows"} & set(frame.columns)
