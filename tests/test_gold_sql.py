"""Gold con Spark local: el mismo SQL de `sql/gold/` sobre datos de Silver sintéticos.

`to_local` sólo renombra tablas (`pitwall.silver.x` -> `silver_x`, `CREATE TABLE` -> vista
temporal); la lógica que se prueba es la que corre en el warehouse. Una carrera de un piloto con
vueltas de 90 s; la de entrada (10) dura 100 s y la de salida (11) 108 s, así que una parada normal
pierde 100 + 108 - 2 x 90 = 28 s.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("pyspark")  # el job `quality` del CI no instala PySpark

from pitwall.gold import TABLES, statement, to_local  # noqa: E402
from tests.spark_support import values_df  # noqa: E402

pytestmark = pytest.mark.spark

SESSION = 1
T0 = datetime(2024, 6, 30, 13, 0, tzinfo=UTC)
DURATIONS = {n: 90.0 for n in range(1, 21)} | {10: 100.0, 11: 108.0}
TWO_STINTS = [(1, "MEDIUM", 1, 10, 0), (2, "HARD", 11, 20, 0)]

DDL = {
    "meetings": "meeting_key BIGINT, circuit_type STRING, country_name STRING, location STRING",
    "sessions": "session_key BIGINT, meeting_key BIGINT, year INT, session_name STRING, "
    "circuit_key BIGINT, circuit_short_name STRING, is_cancelled BOOLEAN, date_end TIMESTAMP",
    "drivers": "session_key BIGINT, driver_number BIGINT",
    "laps": "session_key BIGINT, driver_number BIGINT, lap_number BIGINT, date_start TIMESTAMP, "
    "lap_duration DOUBLE, is_pit_out_lap BOOLEAN",
    "stints": "session_key BIGINT, driver_number BIGINT, stint_number BIGINT, compound STRING, "
    "lap_start BIGINT, lap_end BIGINT, tyre_age_at_start BIGINT",
    "pit_stops": "session_key BIGINT, driver_number BIGINT, lap_number BIGINT, date TIMESTAMP, "
    "lane_duration DOUBLE",
    "race_control": "session_key BIGINT, date TIMESTAMP, category STRING, flag STRING, "
    "message STRING, lap_number BIGINT",
    "weather": "session_key BIGINT, date TIMESTAMP, rainfall BOOLEAN",
}


def lap_table(durations, out_laps=(), driver=1):
    """Vueltas seguidas desde T0: las filas, el inicio de cada vuelta y el final de la última."""
    starts, rows, t = {}, [], T0
    for n in sorted(durations):
        starts[n] = t
        rows.append((SESSION, driver, n, t, durations[n], n in out_laps))
        t += timedelta(seconds=durations[n])
    return rows, starts, t


def pit(lap, starts, lane=21.5, driver=1):
    """`pit.date` es el instante de SALIDA del carril: unos segundos después de empezar L+1."""
    return (SESSION, driver, lap, starts[lap + 1] + timedelta(seconds=3), lane)


def event(starts, lap, message, offset=10, category="Other", flag=None):
    return (SESSION, starts[lap] + timedelta(seconds=offset), category, flag, message, lap)


def register(spark, name, rows):
    """Silver sintético como vista temporal. Sin filas: tabla vacía con el esquema."""
    if rows:
        values_df(spark, list(rows), DDL[name]).createOrReplaceTempView(f"silver_{name}")
        return
    nulls = tuple(None for _ in DDL[name].split(","))
    values_df(spark, [nulls], DDL[name]).where("1 = 0").createOrReplaceTempView(f"silver_{name}")


def run_gold(
    spark,
    laps,
    end,
    stints,
    pits=(),
    control=(),
    rainfall=False,
    patch=None,
    weather=None,
    year=2024,
    extra_sessions=(),
):
    """Corre los ocho archivos de Gold en orden y devuelve las filas de cada tabla por nombre.

    `stints` son (stint_number, compound, lap_start, lap_end, tyre_age_at_start) del piloto 1, o
    con el piloto al principio. `weather` reemplaza la única medición de `rainfall` por una lista
    de (instante, lluvia). `year` es la temporada de la carrera y `extra_sessions` agrega filas
    al catálogo `sessions` (por ejemplo una carrera futura, sin vueltas).

    `patch` es {tabla: (viejo, nuevo)} para cambiar un texto del SQL; falla si no lo encuentra,
    así una prueba no pasa sin haber tocado nada.
    """
    register(spark, "meetings", [(1, "Permanent", "Austria", "Spielberg")])
    register(
        spark,
        "sessions",
        [(SESSION, 1, year, "Race", 19, "Spielberg", False, end), *extra_sessions],
    )
    drivers = sorted({row[1] for row in laps})
    register(spark, "drivers", [(SESSION, d) for d in drivers])
    register(spark, "laps", laps)
    register(spark, "stints", [(SESSION, *s) if len(s) == 6 else (SESSION, 1, *s) for s in stints])
    register(spark, "pit_stops", pits)
    finish = (SESSION, end, "Flag", "CHEQUERED", "CHEQUERED FLAG", None)
    register(spark, "race_control", [*control, finish])
    register(spark, "weather", [(SESSION, t, r) for t, r in (weather or [(T0, rainfall)])])

    # Una vista temporal se vuelve a calcular entera, con todo lo de aguas arriba, en cada acción.
    # Materializar cada tabla al crearla (`localCheckpoint`) y reemplazar la vista por el resultado
    # baja una corrida de minutos a segundos.
    result = {}
    for table in TABLES:
        sql = statement(table)
        if patch and table.name in patch:
            old, new = patch[table.name]
            assert old in sql, f"el parche no encuentra {old!r} en {table.name}"
            sql = sql.replace(old, new)
        spark.sql(to_local(sql))
        frame = spark.table(f"gold_{table.name}").localCheckpoint()
        frame.createOrReplaceTempView(f"gold_{table.name}")
        keys = ", ".join(table.keys)
        assert frame.groupBy(*table.keys).count().where("count > 1").count() == 0, (
            f"{table.name}: clave repetida ({keys})"
        )
        assert frame.where(" OR ".join(f"{k} IS NULL" for k in table.keys)).count() == 0
        result[table.name] = [row.asDict() for row in frame.collect()]
    return result


def standard(
    spark, stints=TWO_STINTS, out_laps=(11,), pits=(10,), control=None, weather=None, **kw
):
    """La parada de referencia, con las variantes que cada prueba cambia."""
    laps, starts, end = lap_table(DURATIONS, out_laps)
    controls = control(starts) if control else []
    stops = [pit(lap, starts) for lap in pits]
    return starts, run_gold(spark, laps, end, stints, stops, controls, weather=weather, **kw)


def by_type(gold):
    return {row["period_type"]: row for row in gold["race_control_periods"]}


def clean_lap_numbers(gold):
    return sorted(row["lap_number"] for row in gold["fct_clean_laps"])


def test_parada_en_verde_pierde_la_diferencia_con_la_referencia(spark):
    _, gold = standard(spark)
    [stop] = gold["fct_pit_loss"]
    assert stop["exclusion_reason"] is None
    assert stop["pit_loss_s"] == pytest.approx(28.0)
    assert stop["baseline_lap_duration"] == pytest.approx(90.0)
    assert (stop["stint_before"], stop["stint_after"]) == (1, 2)
    assert stop["track_status"] == "VERDE" and stop["in_main_figure"] is True
    [agg] = gold["agg_pit_loss"]
    assert (agg["n_stops_main"], agg["pit_loss_median_s"]) == (1, pytest.approx(28.0))
    # La vuelta de entrada y la de salida no son vueltas limpias.
    assert 10 not in clean_lap_numbers(gold) and 11 not in clean_lap_numbers(gold)
    assert clean_lap_numbers(gold) == [n for n in range(2, 21) if n not in (10, 11)]


@pytest.mark.parametrize("stints", [TWO_STINTS, [(1, "MEDIUM", 1, 9, 0), (2, "HARD", 10, 20, 0)]])
def test_el_limite_entre_stints_no_cambia_la_pérdida(spark, stints):
    """En algunas carreras el stint siguiente empieza en L y no en L+1: se mira L-1 y L+2."""
    _, gold = standard(spark, stints=stints)
    [stop] = gold["fct_pit_loss"]
    assert stop["has_tyre_change"] is True
    assert stop["pit_loss_s"] == pytest.approx(28.0)


def test_salida_sin_marca_se_excluye_y_se_cuenta(spark):
    _, gold = standard(spark, out_laps=())
    [stop] = gold["fct_pit_loss"]
    assert stop["exclusion_reason"] == "salida_sin_marca"
    assert stop["pit_loss_s"] is None and stop["in_main_figure"] is False
    [cov] = gold["pit_loss_coverage"]
    assert cov["stops_without_exit"] == 1 and cov["stops_valid"] == 0


def test_parada_consecutiva_se_calcula_pero_queda_fuera_de_la_cifra_principal(spark):
    _, gold = standard(spark, pits=(10, 11), out_laps=(11, 12))
    stops = {row["lap_number"]: row for row in gold["fct_pit_loss"]}
    assert stops[10]["is_consecutive"] and stops[11]["is_consecutive"]
    assert not stops[10]["in_main_figure"] and not stops[11]["in_main_figure"]
    assert stops[10]["pit_loss_s"] is not None
    assert gold["agg_pit_loss"][0]["n_stops_main"] == 0
    assert gold["agg_pit_loss"][0]["pit_loss_median_s"] is None


def test_bandera_roja_excluye_la_parada_y_la_vuelta_de_relanzamiento(spark):
    def control(s):
        return [
            event(s, 8, "RED FLAG", category="Flag", flag="RED"),
            event(s, 12, "SESSION STARTED"),
        ]

    starts, gold = standard(spark, control=control)
    red = by_type(gold)["RED_FLAG"]
    assert red["closed_by"] == "SESSION_STARTED" and red["closed_explicitly"] is True
    assert red["duration_s"] == pytest.approx((starts[12] - starts[8]).total_seconds())
    [stop] = gold["fct_pit_loss"]
    assert stop["exclusion_reason"] == "bandera_roja" and stop["track_status"] == "ROJA"
    assert stop["pit_loss_s"] is None
    # 8 a 12 se solapan con la roja y la 13 es la primera que arranca después de ella.
    assert clean_lap_numbers(gold) == [2, 3, 4, 5, 6, 7, *range(14, 21)]
    assert gold["agg_pit_loss"][0]["n_stops_red"] == 1


def test_auto_de_seguridad_cierra_un_virtual_abierto(spark):
    def control(s):
        return [
            event(s, 5, "VIRTUAL SAFETY CAR DEPLOYED"),
            event(s, 6, "SAFETY CAR DEPLOYED"),
            event(s, 8, "SAFETY CAR IN THIS LAP"),
        ]

    starts, gold = standard(spark, control=control, pits=(15,), out_laps=(16,))
    periods = by_type(gold)
    vsc, sc = periods["VIRTUAL_SAFETY_CAR"], periods["SAFETY_CAR"]
    assert vsc["closed_by"] == "SC_DEPLOYED" and vsc["closed_explicitly"] is False
    assert vsc["duration_s"] == pytest.approx((starts[6] - starts[5]).total_seconds())
    assert sc["closed_by"] == "SC_IN_THIS_LAP" and sc["closed_explicitly"] is True
    assert len(gold["race_control_periods"]) == 2
    # 5 a 8 neutralizadas y la 9 es el relanzamiento: sólo quedan 2, 3, 4 y 10 en adelante.
    assert clean_lap_numbers(gold)[:4] == [2, 3, 4, 10]


def test_roja_cierra_un_auto_de_seguridad_y_el_relanzamiento_es_otro_periodo(spark):
    def control(s):
        return [
            event(s, 5, "SAFETY CAR DEPLOYED"),
            event(s, 6, "RED FLAG", category="Flag", flag="RED"),
            event(s, 9, "SESSION STARTED"),
            event(s, 9, "ROLLING START", offset=40),
        ]

    starts, gold = standard(spark, control=control, pits=(15,), out_laps=(16,))
    periods = by_type(gold)
    assert periods["SAFETY_CAR"]["closed_by"] == "RED"
    assert periods["SAFETY_CAR"]["closed_explicitly"] is False
    assert periods["RED_FLAG"]["closed_by"] == "SESSION_STARTED"
    restart = periods["SC_RESTART"]
    assert restart["closed_by"] == "ROLLING_START" and restart["closed_explicitly"] is True
    assert restart["duration_s"] == pytest.approx(30.0)
    assert len(gold["race_control_periods"]) == 3


def test_parada_bajo_auto_de_seguridad_se_calcula_pero_no_va_en_la_cifra_principal(spark):
    def control(s):
        return [event(s, 9, "SAFETY CAR DEPLOYED"), event(s, 12, "SAFETY CAR IN THIS LAP")]

    _, gold = standard(spark, control=control)
    [stop] = gold["fct_pit_loss"]
    assert stop["track_status"] == "NEUTRALIZADA"
    assert stop["exclusion_reason"] is None and stop["pit_loss_s"] is not None
    assert stop["in_main_figure"] is False
    [agg] = gold["agg_pit_loss"]
    assert agg["n_stops_neutralized"] == 1 and agg["n_stops_main"] == 0


def test_vuelta_sin_stint_o_con_dos_no_es_limpia(spark):
    laps, _, end = lap_table(DURATIONS)
    stints = [(1, "MEDIUM", 1, 5, 0), (2, "MEDIUM", 7, 12, 0), (3, "HARD", 12, 20, 0)]
    gold = run_gold(spark, laps, end, stints)
    # La 6 no la cubre ningún stint y la 12 la cubren dos.
    assert clean_lap_numbers(gold) == [2, 3, 4, 5, 7, 8, 9, 10, 11, *range(13, 21)]


def test_vuelta_uno_y_vueltas_fuera_de_rango_no_son_limpias(spark):
    durations = DURATIONS | {5: 59.9, 6: 200.1, 7: 200.0}
    laps, _, end = lap_table(durations)
    gold = run_gold(spark, laps, end, [(1, "MEDIUM", 1, 20, 0)])
    numbers = clean_lap_numbers(gold)
    assert 1 not in numbers and 5 not in numbers and 6 not in numbers
    assert 7 in numbers, "200,0 s está dentro del rango (el límite es inclusivo)"


def test_carrera_mojada_calcula_la_pérdida_pero_queda_fuera_de_la_cifra_y_de_la_degradación(spark):
    stints = [(1, "MEDIUM", 1, 10, 0), (2, "INTERMEDIATE", 11, 20, 0)]
    _, gold = standard(spark, stints=stints)
    [stop] = gold["fct_pit_loss"]
    assert stop["race_is_wet"] is True and stop["pit_loss_s"] is not None
    assert stop["in_main_figure"] is False
    assert all(row["race_is_wet"] for row in gold["fct_clean_laps"])
    assert gold["agg_degradation"] == []
    assert gold["pit_loss_coverage"][0]["race_is_wet"] is True


def test_lluvia_sin_neumático_de_lluvia_también_marca_la_carrera_mojada(spark):
    _, gold = standard(spark, rainfall=True)
    assert gold["fct_pit_loss"][0]["race_is_wet"] is True


def degradation_race(spark, patch=None):
    """Dos stints de MEDIUM con ritmos base muy distintos y la misma pendiente real, 0,05 s/vuelta.

    El segundo es más rápido y de neumáticos más viejos (tyre_age_at_start 20): una pendiente
    agrupada sin centrar saldría mucho menor que 0,05.
    """
    durations = {1: 95.0}
    for lap in range(2, 31):
        durations[lap] = 92.0 + 0.05 * (lap - 1)
    for lap in range(31, 59):
        durations[lap] = 85.0 + 0.05 * (20 + lap - 31)
    laps, _, end = lap_table(durations)
    stints = [(1, "MEDIUM", 1, 30, 0), (2, "MEDIUM", 31, 58, 20)]
    return run_gold(spark, laps, end, stints, patch=patch)


def test_degradación_usa_la_pendiente_dentro_del_stint(spark):
    gold = degradation_race(spark)
    [cell] = gold["agg_degradation"]
    assert (cell["compound"], cell["season"], cell["n_stints"]) == ("MEDIUM", 2024, 2)
    assert cell["n_laps"] == 57  # 29 + 28; la vuelta 1 no entra
    assert cell["slope_s_per_lap"] == pytest.approx(0.05, abs=1e-9)
    assert cell["slope_fuel_corrected_s_per_lap"] == pytest.approx(0.05, abs=1e-9)  # f = 0
    assert cell["residual_stddev_s"] == pytest.approx(0.0, abs=1e-6)
    assert cell["is_reliable"] is False, "2 stints no alcanzan el mínimo de model_params"
    assert (cell["tyre_age_min"], cell["tyre_age_max"]) == (1, 47)


def test_corrección_por_combustible_sale_del_único_parámetro(spark):
    old = "('fuel_effect_s_per_lap', 0.0D"
    gold = degradation_race(spark, patch={"model_params": (old, "('fuel_effect_s_per_lap', 0.03D")})
    [cell] = gold["agg_degradation"]
    assert cell["slope_s_per_lap"] == pytest.approx(0.05, abs=1e-9)
    assert cell["slope_fuel_corrected_s_per_lap"] == pytest.approx(0.08, abs=1e-9)
    params = {row["name"]: row for row in gold["model_params"]}
    assert params["fuel_effect_s_per_lap"]["status"] == "supuesto"


def test_dim_circuit_y_cobertura_de_la_carrera(spark):
    _, gold = standard(spark)
    [circuit] = gold["dim_circuit"]
    assert (circuit["circuit_key"], circuit["circuit_short_name"]) == (19, "Spielberg")
    assert (circuit["races"], circuit["seasons"]) == (1, 1)
    [cov] = gold["pit_loss_coverage"]
    assert (cov["laps_missing"], cov["laps_status"], cov["pit_status"]) == (
        0,
        "completa",
        "completa",
    )
    assert (cov["pit_rows"], cov["out_laps"], cov["stops_main"]) == (1, 1, 1)


def test_una_sola_medición_con_lluvia_no_moja_una_carrera_con_slicks(spark):
    # Una medición al final (la vuelta 20 arranca con lluvia): 1 de 20 vueltas, bajo el umbral.
    _, starts, _ = lap_table(DURATIONS)
    weather = [(T0, False), (starts[20], True)]
    _, gold = standard(spark, weather=weather)
    assert gold["fct_pit_loss"][0]["race_is_wet"] is False
    assert gold["fct_pit_loss"][0]["in_main_figure"] is True
    # Con lluvia desde la vuelta 15 son 6 de 20 vueltas y la carrera pasa a mojada.
    weather = [(T0, False), (starts[15], True)]
    _, gold = standard(spark, weather=weather)
    assert gold["fct_pit_loss"][0]["race_is_wet"] is True


def test_salida_marcada_sin_fila_de_pit_invalida_la_vuelta_de_entrada(spark):
    _, gold = standard(spark, pits=())
    assert 10 not in clean_lap_numbers(gold) and 11 not in clean_lap_numbers(gold)
    assert gold["pit_loss_coverage"][0]["pit_status"] == "sin_pit"


def test_salida_marcada_en_la_misma_vuelta_del_pit_no_invalida_la_anterior(spark):
    """En 108 pasos de 2024-2025 la marca de salida cae en L y no en L+1."""
    _, gold = standard(spark, out_laps=(10,))
    assert 9 in clean_lap_numbers(gold)


def test_carrera_sin_paradas_ni_salidas_no_figura_con_cobertura_completa(spark):
    _, gold = standard(spark, pits=(), out_laps=())
    [cov] = gold["pit_loss_coverage"]
    assert cov["pit_status"] == "sin_datos" and cov["laps_status"] == "completa"


def test_entrada_dentro_de_la_vuelta_de_entrada(spark):
    laps, starts, end = lap_table(DURATIONS, (11,))
    far = (SESSION, 1, 10, starts[11] + timedelta(seconds=3), 200.0)  # entra 197 s antes de L+1
    gold = run_gold(spark, laps, end, TWO_STINTS, [far])
    assert gold["fct_pit_loss"][0]["entry_in_lap"] is False
    _, gold = standard(spark)
    assert gold["fct_pit_loss"][0]["entry_in_lap"] is True


def test_paso_largo_se_marca_y_se_conserva_pero_no_va_en_la_cifra_principal(spark):
    laps, starts, end = lap_table(DURATIONS, (11,))
    stop = (SESSION, 1, 10, starts[11] + timedelta(seconds=3), 75.0)
    gold = run_gold(spark, laps, end, TWO_STINTS, [stop])
    [row] = gold["fct_pit_loss"]
    assert row["lane_over_60s"] is True and row["pit_loss_s"] is not None
    assert row["in_main_figure"] is False


def test_sin_cambio_de_stint_no_es_una_parada_de_la_cifra_principal(spark):
    _, gold = standard(spark, stints=[(1, "MEDIUM", 1, 20, 0)])
    [row] = gold["fct_pit_loss"]
    assert row["has_tyre_change"] is False and row["in_main_figure"] is False
    assert row["pit_loss_s"] == pytest.approx(28.0)


def test_referencia_insuficiente_si_no_quedan_vueltas_limpias_de_los_stints_vecinos(spark):
    durations = DURATIONS | {n: 250.0 for n in (*range(2, 10), *range(12, 21))}
    laps, starts, end = lap_table(durations, (11,))
    gold = run_gold(spark, laps, end, TWO_STINTS, [pit(10, starts)])
    [row] = gold["fct_pit_loss"]
    assert row["exclusion_reason"] == "referencia_insuficiente" and row["pit_loss_s"] is None


def test_un_virtual_solo_no_descarta_la_vuelta_de_relanzamiento(spark):
    def control(s):
        return [
            event(s, 5, "VIRTUAL SAFETY CAR DEPLOYED"),
            event(s, 8, "VIRTUAL SAFETY CAR ENDING"),
        ]

    _, gold = standard(spark, control=control, pits=(15,), out_laps=(16,))
    assert by_type(gold)["VIRTUAL_SAFETY_CAR"]["closed_explicitly"] is True
    numbers = clean_lap_numbers(gold)
    assert 9 in numbers and not {5, 6, 7, 8} & set(numbers)


def test_vocabulario_vsc_y_espacios_sobrantes_en_los_mensajes(spark):
    def control(s):
        return [event(s, 5, "  VSC DEPLOYED  "), event(s, 8, "VSC ENDING")]

    _, gold = standard(spark, control=control, pits=(15,), out_laps=(16,))
    assert by_type(gold)["VIRTUAL_SAFETY_CAR"]["closed_by"] == "VSC_ENDING"


def test_roja_y_sesión_abortada_son_un_solo_periodo(spark):
    def control(s):
        return [
            event(s, 8, "RED FLAG", category="Flag", flag="RED"),
            event(s, 8, "SESSION ABORTED", offset=12),
            event(s, 12, "SESSION STARTED"),
        ]

    _, gold = standard(spark, control=control, pits=(15,), out_laps=(16,))
    reds = [r for r in gold["race_control_periods"] if r["period_type"] == "RED_FLAG"]
    assert len(reds) == 1 and reds[0]["closed_explicitly"] is True


def test_auto_de_seguridad_que_termina_con_la_carrera_cierra_en_la_bandera_a_cuadros(spark):
    def control(s):
        return [event(s, 18, "SAFETY CAR DEPLOYED")]

    starts, gold = standard(spark, control=control, pits=(), out_laps=())
    [sc] = gold["race_control_periods"]
    assert sc["closed_by"] == "FINISH" and sc["closed_explicitly"] is False


def test_dos_pilotos_no_mezclan_su_referencia(spark):
    """Un join sin `driver_number` mezclaría los ritmos de 90 y 100 s y se vería acá."""
    laps1, starts1, end1 = lap_table(DURATIONS, (11,), driver=1)
    durations2 = {n: 100.0 for n in range(1, 21)} | {12: 110.0, 13: 118.0}
    laps2, starts2, end2 = lap_table(durations2, (13,), driver=2)
    stints = [*TWO_STINTS, (2, 1, "SOFT", 1, 12, 0), (2, 2, "HARD", 13, 20, 0)]
    pits = [pit(10, starts1), pit(12, starts2, driver=2)]
    gold = run_gold(spark, [*laps1, *laps2], max(end1, end2), stints, pits)
    losses = {r["driver_number"]: r["pit_loss_s"] for r in gold["fct_pit_loss"]}
    assert losses == {1: pytest.approx(28.0), 2: pytest.approx(28.0)}
    assert gold["agg_pit_loss"][0]["n_stops_main"] == 2


def test_la_brecha_entre_referencia_y_ritmo_local_marca_la_parada_sin_excluirla(spark):
    """Ritmo de 100 s lejos de la parada y de 90 s alrededor: la mediana del stint queda en 100."""
    durations = DURATIONS | {n: 100.0 for n in (*range(2, 7), *range(15, 21))}
    laps, starts, end = lap_table(durations, (11,))
    gold = run_gold(spark, laps, end, TWO_STINTS, [pit(10, starts)])
    [row] = gold["fct_pit_loss"]
    assert row["baseline_lap_duration"] == pytest.approx(100.0)
    assert row["local_pace_s"] == pytest.approx(90.0)
    assert row["baseline_gap_s"] == pytest.approx(10.0)
    assert row["baseline_drift"] is True and row["in_main_figure"] is True


def test_sin_brecha_la_parada_no_queda_marcada(spark):
    _, gold = standard(spark)
    [row] = gold["fct_pit_loss"]
    assert row["baseline_gap_s"] == pytest.approx(0.0)
    assert row["baseline_drift"] is False


def test_carrera_futura_del_calendario_no_entra_en_ninguna_tabla(spark):
    """OpenF1 publica el calendario del año siguiente: la carrera sin terminar llega a `sessions`
    sin vueltas y no debe sumar circuitos ni filas de cobertura ni de períodos."""
    future = datetime.now(UTC) + timedelta(days=60)
    calendar = [
        (2, 2, 2027, "Race", 20, "Melbourne", False, future),
        (3, 2, 2027, "Race", 21, "Sakhir", False, None),  # sin date_end: no se sabe si terminó
    ]
    laps, starts, end = lap_table(DURATIONS, (11,))
    gold = run_gold(spark, laps, end, TWO_STINTS, [pit(10, starts)], extra_sessions=calendar)
    assert [row["circuit_key"] for row in gold["dim_circuit"]] == [19]
    assert [row["session_key"] for row in gold["pit_loss_coverage"]] == [SESSION]
    assert {row["session_key"] for row in gold["fct_pit_loss"]} == {SESSION}
    assert {row["session_key"] for row in gold["fct_clean_laps"]} == {SESSION}


def test_la_carrera_que_ya_terminó_sigue_entrando(spark):
    past = datetime.now(UTC) - timedelta(days=1)
    calendar = [(2, 2, 2027, "Race", 20, "Melbourne", False, past)]
    laps, starts, end = lap_table(DURATIONS, (11,))
    gold = run_gold(spark, laps, end, TWO_STINTS, [pit(10, starts)], extra_sessions=calendar)
    assert sorted(row["circuit_key"] for row in gold["dim_circuit"]) == [19, 20]


@pytest.mark.parametrize(
    ("year", "in_figure"), [(2023, False), (2024, True), (2025, True), (2026, False)]
)
def test_la_cifra_de_pérdida_sólo_cuenta_las_temporadas_de_model_params(spark, year, in_figure):
    """`fct_pit_loss` conserva todas las temporadas; `agg_pit_loss` sólo 2024 a 2025."""
    _, gold = standard(spark, year=year)
    [stop] = gold["fct_pit_loss"]
    assert stop["season"] == year and stop["in_main_figure"] is True
    assert len(gold["agg_pit_loss"]) == (1 if in_figure else 0)
    params = {row["name"]: row["value"] for row in gold["model_params"]}
    assert (params["pit_loss_first_season"], params["pit_loss_last_season"]) == (2024.0, 2025.0)


# --- S7: tipo de neutralización de la parada (SPEC-003 §4) ---------------------------------------
#
# `track_status` dice SI hubo neutralización; estas dos columnas dicen DE QUÉ TIPO.
# `neutralization_window` mira la ventana de dos vueltas y `neutralization_at_entry` el instante de
# entrada al carril, que es el que usa P4. Con la parada de referencia la entrada cae en
# `starts[10] + 81,5 s` (salida del carril 3 s después de empezar L+1, menos 21,5 s de carril).


def test_parada_en_verde_no_tiene_tipo_de_neutralización(spark):
    _, gold = standard(spark)
    [stop] = gold["fct_pit_loss"]
    assert stop["neutralization_window"] == "GREEN"
    assert stop["neutralization_at_entry"] == "GREEN"
    assert (stop["window_safety_car"], stop["window_virtual_safety_car"]) == (False, False)
    assert stop["in_main_figure"] is True


def test_parada_bajo_auto_de_seguridad_dice_el_tipo_en_las_dos_columnas(spark):
    def control(s):
        return [event(s, 9, "SAFETY CAR DEPLOYED"), event(s, 12, "SAFETY CAR IN THIS LAP")]

    _, gold = standard(spark, control=control)
    [stop] = gold["fct_pit_loss"]
    assert stop["track_status"] == "NEUTRALIZADA"
    assert stop["neutralization_window"] == "SAFETY_CAR"
    assert stop["neutralization_at_entry"] == "SAFETY_CAR"
    assert stop["window_safety_car"] is True and stop["window_virtual_safety_car"] is False
    assert stop["in_main_figure"] is False


def test_parada_bajo_virtual_se_distingue_del_auto_de_seguridad(spark):
    def control(s):
        return [
            event(s, 9, "VIRTUAL SAFETY CAR DEPLOYED"),
            event(s, 12, "VIRTUAL SAFETY CAR ENDING"),
        ]

    _, gold = standard(spark, control=control)
    [stop] = gold["fct_pit_loss"]
    assert stop["track_status"] == "NEUTRALIZADA"
    assert stop["neutralization_window"] == "VIRTUAL_SAFETY_CAR"
    assert stop["neutralization_at_entry"] == "VIRTUAL_SAFETY_CAR"
    assert stop["window_virtual_safety_car"] is True and stop["window_safety_car"] is False


def test_el_régimen_de_la_entrada_no_es_el_de_la_ventana_si_el_período_ya_terminó(spark):
    """El caso de Zandvoort 2025: la ventana toca el auto de seguridad y la entrada ya es verde.

    El auto de seguridad termina 10 s después de empezar la vuelta de entrada, así que la ventana
    [inicio de L, fin de L+1] se solapa con el período, pero el piloto entra al carril 81,5 s más
    tarde, con la pista ya verde. `track_status` no puede distinguirlo; P4 necesita que sí.
    """

    def control(s):
        return [
            event(s, 9, "SAFETY CAR DEPLOYED"),
            event(s, 10, "SAFETY CAR IN THIS LAP", offset=10),
        ]

    _, gold = standard(spark, control=control)
    [stop] = gold["fct_pit_loss"]
    assert stop["neutralization_window"] == "SAFETY_CAR"
    assert stop["neutralization_at_entry"] == "GREEN"
    assert stop["track_status"] == "NEUTRALIZADA"


def test_la_roja_gana_sobre_el_auto_de_seguridad_en_el_tipo_de_la_ventana(spark):
    def control(s):
        return [
            event(s, 9, "SAFETY CAR DEPLOYED"),
            event(s, 10, "RED FLAG", category="Flag", flag="RED"),
            event(s, 13, "SESSION STARTED", category="SessionStatus"),
        ]

    _, gold = standard(spark, control=control)
    [stop] = gold["fct_pit_loss"]
    assert stop["neutralization_window"] == "RED_FLAG"
    assert stop["exclusion_reason"] == "bandera_roja"


def test_el_tipo_de_neutralización_no_cambia_la_cifra_principal(spark):
    """Las columnas de S7 son informativas: `in_main_figure` y `pit_loss_s` no las miran."""
    _, gold = standard(spark)
    [stop] = gold["fct_pit_loss"]
    assert stop["pit_loss_s"] == pytest.approx(28.0)
    assert stop["in_main_figure"] is True
    [agg] = gold["agg_pit_loss"]
    assert agg["n_stops_main"] == 1
