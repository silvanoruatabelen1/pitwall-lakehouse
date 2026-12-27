"""Las consultas del reporte de calidad con Spark local sobre Bronze y Silver sintéticos.

Silver y cuarentena se arman con las mismas funciones del pipeline (`checked_frame`, `silver_frame`)
y cada tabla es una vista global temporal (`global_temp.b_laps`, `s_laps`, `g_<tabla>`): el SQL de
`quality` se prueba tal cual, y sólo se traducen los nombres, como hace `gold.to_local`. Spark en
Windows no puede escribir tablas sin `winutils`, y así el test corre igual en local y en el CI.
"""

from __future__ import annotations

import json
import re
from collections import Counter

import pytest

pytest.importorskip("pyspark")  # el job `quality` del CI no instala PySpark

from pitwall import quality  # noqa: E402
from pitwall.bronze import ENDPOINTS  # noqa: E402
from pitwall.gold import GoldTable  # noqa: E402
from pitwall.silver import SPECS, checked_frame, quarantine_frame, silver_frame  # noqa: E402
from tests.spark_support import bronze, landing_path, values_df  # noqa: E402

pytestmark = pytest.mark.spark

LAYOUT = quality.Layout()
DATE = "2024-06-30T13:00:00+00:00"
GOOD = {"lap_duration": 90.0, "is_pit_out_lap": False}


def lap(number, driver, run="r1", **extra):
    return {
        "session_key": 1,
        "driver_number": driver,
        "lap_number": number,
        **GOOD,
        "_run": run,
        **extra,
    }


# Cada endpoint con sus registros. Los comentarios dicen qué destino debe tener cada fila.
RECORDS = {
    "meetings": [{"meeting_key": 1, "year": 2024, "circuit_key": 19}],
    "sessions": [
        {"session_key": 1, "meeting_key": 1, "year": 2024, "session_name": "Race"},
        {"session_key": 1, "meeting_key": 1, "year": 2024, "session_name": "Race"},  # idéntica
    ],
    "drivers": [
        {"session_key": 1, "driver_number": 1},
        {"session_key": 1, "driver_number": 2},
    ],
    "laps": [
        lap(1, 1, "r1"),  # extracción reemplazada
        lap(2, 1, "r1"),  # extracción reemplazada
        lap(1, 1, "r2"),
        lap(2, 1, "r2"),
        lap(3, 1, "r2", lap_duration=10.0),  # DQ-03: advertencia, sigue en Silver
        lap(1, 2, "r2"),
        lap(1, 9, "r2"),  # el piloto 9 no está en `drivers`: cuarentena por DQ-06
        lap(None, 1, "r2"),  # sin clave: cuarentena por DQ-01
    ],
    "stints": [
        {
            "session_key": 1,
            "driver_number": 1,
            "stint_number": 1,
            "compound": "MEDIUM",
            "lap_start": 1,
            "lap_end": 3,
            "tyre_age_at_start": 0,
        }
    ],
    "pit": [{"session_key": 1, "driver_number": 1, "lap_number": 2, "date": DATE}],
    "race_control": [{"session_key": 1, "date": DATE, "message": "CHEQUERED FLAG"}],
    # 100 mediciones, una con datos rescatados: 1 % justo, el límite de `RESCUED_ERROR_SHARE`.
    "weather": [
        {
            "session_key": 1,
            "date": f"2024-06-30T13:{minute // 60:02d}:{minute % 60:02d}+00:00",
            "rainfall": 0,
            **({"_rescued_data": '{"x": 1}'} if minute == 0 else {}),
        }
        for minute in range(100)
    ],
}


def manifest_for(records: dict[str, list[dict]]) -> list[dict]:
    """Una línea SUCCEEDED por archivo, con las filas que el archivo tiene."""
    files: Counter[tuple] = Counter()
    for endpoint, rows in records.items():
        for row in rows:
            session = row.get("_path_session", row.get("session_key"))
            files[(endpoint, row.get("season", 2024), session, row.get("_run", "r1"))] += 1
    lines = []
    for (endpoint, season, session, run), count in files.items():
        catalog = endpoint in ("meetings", "sessions")
        lines.append(
            {
                "season": season,
                "endpoint": endpoint,
                "session_key": None if catalog else session,
                "status": "SUCCEEDED",
                "record_count": count,
                "path": landing_path(endpoint, season, session, run),
                "reason": None,
            }
        )
    return lines


def text(lines: list[dict]) -> str:
    return "\n".join(json.dumps(line) for line in lines) + "\n"


# Un nombre de tabla de Unity Catalog fuera de un literal; `'pitwall.silver.laps' AS t` queda igual.
TABLE = re.compile(r"(?<!')pitwall\.(bronze|silver|gold)\.(\w+)")


def to_local(sql: str) -> str:
    return TABLE.sub(lambda m: f"global_temp.{m.group(1)[0]}_{m.group(2)}", sql)


ANSWERS: dict[str, list[dict]] = {}


def run_sql_in(spark):
    """Ejecuta el SQL del reporte. Las vistas no cambian entre pruebas, así que cada consulta se
    responde una sola vez: lo que varía de una prueba a otra es el manifiesto, no los datos."""

    def run(sql: str) -> list[dict]:
        if sql not in ANSWERS:
            ANSWERS[sql] = [row.asDict() for row in spark.sql(to_local(sql)).collect()]
        return ANSWERS[sql]

    return run


def publish(frame, name: str) -> None:
    """La tabla como vista global temporal ya materializada (si no, cada consulta recalcula)."""
    frame.localCheckpoint().createOrReplaceGlobalTempView(name)


@pytest.fixture(scope="module")
def warehouse(spark):
    """Bronze, Silver y cuarentena de la escena, y dos tablas de Gold de mentira."""
    names = []

    def put(frame, name):
        publish(frame, name)
        names.append(name)

    for endpoint in ENDPOINTS:
        put(bronze(spark, endpoint, *RECORDS[endpoint]), f"b_{endpoint}")
    checked = {}
    for spec in SPECS:
        refs = {ref.table: checked[ref.table] for ref in spec.references}
        checked[spec.name] = checked_frame(spark.table(f"global_temp.b_{spec.source}"), spec, refs)
        put(silver_frame(checked[spec.name], spec), f"s_{spec.name}")
        put(quarantine_frame(checked[spec.name]), f"s_{spec.name}_quarantine")
    put(values_df(spark, [(1, "a"), (2, "b")], "k BIGINT, v STRING"), "g_g_ok")
    put(values_df(spark, [(1,), (1,)], "k BIGINT"), "g_g_dup")
    yield spark
    for name in names:
        spark.catalog.dropGlobalTempView(name)


GOLD_OK = (GoldTable("g_ok", ("k",), "x.sql"),)
RULES = [("pitwall.silver.laps", "DQ-03", "coalesce(lap_duration BETWEEN 60 AND 200, false)")]


def collect(warehouse, manifest, gold=GOLD_OK, previous=None, rules=RULES):
    return quality.collect(
        run_sql_in(warehouse),
        text(manifest),
        SPECS,
        gold,
        LAYOUT,
        previous_gold=previous,
        expectation_rules=rules,
    )


def one(controls, name, scope, layer=None):
    [found] = [
        c
        for c in controls
        if c.control == name and c.scope == scope and (layer is None or c.layer == layer)
    ]
    return found


def test_la_escena_cierra_sin_errores_y_las_advertencias_son_las_sembradas(warehouse):
    controls = collect(warehouse, manifest_for(RECORDS))
    assert [(c.control, c.scope) for c in quality.failures(controls)] == []
    warned = {(c.control, c.scope) for c in quality.warnings(controls)}
    assert warned == {
        ("datos_rescatados", "weather"),  # una fila rescatada
        ("DQ-03", "laps"),  # una vuelta de 10 s
    }, warned
    assert one(controls, "DQ-03", "laps").observed == "1"


def test_los_destinos_de_las_filas_de_laps_cierran_con_cada_descarte_nombrado(warehouse):
    controls = collect(warehouse, manifest_for(RECORDS))
    identity = one(controls, "bronze_igual_a_silver_mas_cuarentena_mas_descartes", "laps")
    # 8 filas de Bronze = 2 de extracción reemplazada + 4 en Silver + 2 en cuarentena.
    assert identity.ok and identity.observed == "8"
    assert "Silver 4 + cuarentena 2 + descartes 2" in identity.detail
    assert one(controls, "filas", "laps", "bronze").observed == "8"
    assert one(controls, "filas", "laps", "silver").observed == "4"
    assert one(controls, "filas_en_cuarentena", "laps").observed == "2"


def test_la_copia_identica_de_una_sesion_se_cuenta_como_descarte(warehouse):
    controls = collect(warehouse, manifest_for(RECORDS))
    sessions = one(controls, "bronze_igual_a_silver_mas_cuarentena_mas_descartes", "sessions")
    assert sessions.ok and "1 copias idénticas" in sessions.detail


def test_un_archivo_con_otras_filas_que_su_manifiesto_es_error(warehouse):
    lines = manifest_for(RECORDS)
    laps = next(
        x for x in lines if x["endpoint"] == "laps" and x["path"].endswith("part-r2.json.gz")
    )
    laps["record_count"] += 1
    [bad] = quality.failures(collect(warehouse, lines))
    assert (bad.control, bad.scope) == ("bronze_igual_al_manifiesto", "laps")


def test_un_huerfano_que_es_la_ultima_extraccion_es_error_y_el_viejo_advertencia(warehouse):
    lines = manifest_for(RECORDS)
    # Fuera del manifiesto queda el archivo nuevo de laps (Silver lo usa) y el viejo de la 1.
    lines = [x for x in lines if x["endpoint"] != "laps"]
    controls = collect(warehouse, lines)
    assert one(controls, "huerfano_usado_por_silver", "laps").observed == "1"
    assert one(controls, "huerfano_sin_uso", "laps").observed == "1"
    names = {(c.control, c.scope) for c in quality.failures(controls)}
    assert ("huerfano_usado_por_silver", "laps") in names


def test_una_reextraccion_vacia_con_filas_en_silver_advierte_nombrando_la_sesion(warehouse):
    lines = manifest_for(RECORDS)
    lines.append(
        {
            "season": 2024,
            "endpoint": "laps",
            "session_key": 1,
            "status": "SUCCEEDED",
            "record_count": 0,
            "path": None,
            "reason": None,
        }
    )
    controls = collect(warehouse, lines)
    warn = one(controls, "reextraccion_vacia_con_filas_viejas", "laps/2024/session_key=1")
    assert not warn.ok and warn.observed == "4"
    assert not quality.failures(controls)


def test_gold_con_clave_repetida_es_error_y_la_caida_de_filas_advierte(warehouse):
    gold = (*GOLD_OK, GoldTable("g_dup", ("k",), "y.sql"))
    controls = collect(warehouse, manifest_for(RECORDS), gold, previous={"g_ok": 5})
    [bad] = quality.failures(controls)
    assert (bad.layer, bad.scope) == ("gold", "g_dup") and bad.observed == "1 repetidas, 0 nulas"
    drop = one(controls, "gold_sin_caida_de_filas", "g_ok")
    assert not drop.ok and drop.expected == ">= 5"


def test_el_reporte_se_inserta_con_el_texto_generado_y_la_corrida_siguiente_lo_lee(warehouse):
    """`INSERT` no se puede probar sin escribir una tabla: se corre su `VALUES` como consulta, con
    las columnas del DDL, y la consulta de la corrida anterior sobre esa vista."""
    from datetime import UTC, datetime

    spark = warehouse
    controls = collect(spark, manifest_for(RECORDS))
    sql = quality.insert_sql("x", "run-1", datetime.now(UTC), controls)
    values = sql.split(" VALUES ", 1)[1]
    columns = ", ".join(quality.REPORT_COLUMNS)
    frame = spark.sql(f"SELECT * FROM VALUES {values} AS t({columns})")
    assert frame.count() == len(controls)
    assert frame.where("status = 'fail' AND severity = 'error'").count() == 0
    frame.createOrReplaceGlobalTempView("report")
    run = run_sql_in(spark)
    # La corrida siguiente ve a ésta como la anterior...
    rows = run(quality.previous_gold_sql("global_temp.report", "run-2"))
    assert {r["scope"]: int(r["observed"]) for r in rows} == {"g_ok": 2}
    # ...pero un repair de la misma corrida no se toma a sí mismo como la anterior.
    assert run(quality.previous_gold_sql("global_temp.report", "run-1")) == []
