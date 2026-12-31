"""P5: la regla, la tasa de desgaste y la propagación. Sin red ni numpy: sólo biblioteca estándar.

Casos con respuesta conocida: los números están puestos a mano, así que se comprueba el código y no
la física de la Fórmula 1.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta

import pytest

from pitwall import p5


# --- la regla y por qué el coeficiente de vuelta se cancela (criterio P5-1) ----------------------
@pytest.mark.parametrize("coef_vuelta", [-0.2, -0.057, 0.0, 0.05, 0.3])
def test_el_coeficiente_de_vuelta_se_cancela_entre_seguir_y_parar(coef_vuelta):
    """Seguir menos parar, vuelta por vuelta, da r·a·N − L sea cual sea el coeficiente de vuelta."""
    r, a, n, perdida = 0.05, 20, 15, 22.0
    diferencia = p5.time_difference(r, a, n, perdida, coef_vuelta)
    assert diferencia == pytest.approx(r * a * n - perdida)


def test_el_resultado_tampoco_depende_de_en_que_vuelta_de_la_carrera_se_decide():
    a = p5.time_difference(0.05, 20, 15, 22.0, -0.06, lap_now=10)
    b = p5.time_difference(0.05, 20, 15, 22.0, -0.06, lap_now=45)
    assert a == pytest.approx(b)


def test_la_regla_en_el_limite():
    # r·a·N = 0,05 · 20 · 22 = 22,0: justo la pérdida, no conviene (hace falta que la supere)
    assert not p5.extra_stop_pays(0.05, 20, 22, 22.0)
    assert p5.extra_stop_pays(0.05, 20, 23, 22.0)
    assert not p5.extra_stop_pays(0.05, 20, 21, 22.0)


def test_vueltas_de_equilibrio_con_respuesta_conocida():
    assert p5.break_even_laps(0.05, 20, 22.0) == pytest.approx(22.0)
    assert p5.break_even_laps(0.05, 10, 22.0) == pytest.approx(44.0)
    # con tasa o edad no positiva no hay equilibrio
    assert p5.break_even_laps(-0.01, 20, 22.0) is None
    assert p5.break_even_laps(0.05, 0, 22.0) is None


# --- el veredicto de tres estados (criterio P5-4) -------------------------------------------------
def test_veredicto_de_los_tres_estados():
    assert p5.verdict([5.0 + i * 0.01 for i in range(100)]) == p5.CONVIENE
    assert p5.verdict([-5.0 - i * 0.01 for i in range(100)]) == p5.NO_CONVIENE
    assert p5.verdict([-5.0 + i * 0.1 for i in range(100)]) == p5.INDECISO


def scenario(rate: float, loss: float, sd_rate: float = 0.0, sd_loss: float = 0.0, max_age=60):
    rng = random.Random(1)
    n = 2000
    return p5.Scenario(
        [rng.gauss(rate, sd_rate) for _ in range(n)],
        [rng.gauss(loss, sd_loss) for _ in range(n)],
        max_age,
    )


def test_sin_incertidumbre_la_decision_cambia_exacto_en_la_vuelta_de_equilibrio():
    sc = scenario(0.05, 20.0)  # N* = 20 / (0,05 · 20) = 20 con edad 20
    assert sc.decide(20, 19) == p5.NO_CONVIENE
    assert sc.decide(20, 21) == p5.CONVIENE
    th = sc.thresholds(20)
    assert th == {"conviene_desde": 21, "no_conviene_hasta": 19}


def test_con_mucha_incertidumbre_en_la_tasa_el_caso_cercano_no_se_decide():
    sc = scenario(0.05, 20.0, sd_rate=0.03)
    assert sc.decide(20, 20) == p5.INDECISO
    # muy lejos del límite, hasta con esa incertidumbre se decide
    assert sc.decide(30, 2) == p5.NO_CONVIENE


def test_no_se_extrapola_mas_alla_de_las_edades_observadas():
    sc = scenario(0.05, 20.0, max_age=35)
    assert sc.decide(20, 15) != p5.FUERA  # 35: justo en el límite
    assert sc.decide(20, 16) == p5.FUERA  # 36: afuera
    grilla = sc.grid()
    assert grilla["total"][p5.FUERA] > 0
    # lo de afuera no cuenta ni como decidido ni como indeciso
    evaluados = sum(grilla["total"][k] for k in (p5.CONVIENE, p5.NO_CONVIENE, p5.INDECISO))
    assert grilla["resumen"]["en_rango"] == evaluados


def test_el_porcentaje_de_indeciso_sube_con_la_incertidumbre():
    firme = scenario(0.05, 20.0, max_age=80).grid()["resumen"]["pct_indeciso"]
    ruidoso = scenario(0.05, 20.0, sd_rate=0.03, sd_loss=3.0, max_age=80).grid()["resumen"][
        "pct_indeciso"
    ]
    assert firme < 5.0
    assert ruidoso > firme + 20.0


def test_los_sorteos_de_la_tasa_no_se_truncan_en_cero():
    draws = p5.normal_draws(0.01, 0.03, n=2000, seed=3)
    assert min(draws) < 0, "una tasa negativa tiene que poder aparecer"
    assert p5.normal_draws(0.01, 0.03, n=50, seed=3) == p5.normal_draws(0.01, 0.03, n=50, seed=3)


def test_las_vueltas_de_equilibrio_con_tasa_negativa_se_cuentan_aparte():
    sc = scenario(0.01, 20.0, sd_rate=0.03)
    be = sc.break_even(20)
    assert 0 < be["share_rate_positive"] < 1


def test_scenario_exige_la_misma_cantidad_de_sorteos():
    with pytest.raises(ValueError):
        p5.Scenario([0.05, 0.05], [20.0], 40)


# --- la dispersión entre carreras y la replicabilidad (criterios P5-R2 a P5-R4) ------------------
def test_si_todo_el_movimiento_es_error_de_medicion_la_fraccion_real_es_baja():
    rng = random.Random(5)
    se = [0.02] * 40
    pendientes = [0.05 + rng.gauss(0, 0.02) for _ in se]  # sin diferencia real entre carreras
    h = p5.heterogeneity(pendientes, se)
    assert h["real_fraction"] < 0.4


def test_si_el_movimiento_es_real_la_fraccion_real_es_alta():
    rng = random.Random(6)
    se = [0.002] * 40
    pendientes = [0.05 + rng.gauss(0, 0.03) for _ in se]
    h = p5.heterogeneity(pendientes, se)
    assert h["real_fraction"] > 0.9
    assert h["ci_low"] > 0.8


def test_la_fraccion_real_nunca_es_negativa():
    # error de medición declarado mayor que la dispersión: τ² se corta en cero
    h = p5.heterogeneity([0.05, 0.051, 0.049, 0.05], [0.1, 0.1, 0.1, 0.1])
    assert h["tau2"] == 0.0
    assert h["real_fraction"] == 0.0


def test_con_menos_de_tres_carreras_no_se_calcula():
    assert p5.heterogeneity([0.05, 0.06], [0.01, 0.01])["real_fraction"] is None


def circuitos(n: int, ruido: float, seed: int = 11):
    rng = random.Random(seed)
    base = [0.02 + 0.01 * i for i in range(n)]
    a = [b + rng.gauss(0, ruido) for b in base]
    b2 = [b + rng.gauss(0, ruido) for b in base]
    return a, b2, [0.004] * n, [0.004] * n


def test_replica_cuando_el_orden_y_el_nivel_se_sostienen():
    a, b, sa, sb = circuitos(15, 0.002)
    r = p5.replication(a, b, sa, sb)
    assert r["replicates"] is True
    assert r["median_abs_diff"] <= p5.MAX_MEDIAN_ABS_DIFF_S
    assert r["spearman"] >= p5.MIN_SPEARMAN


def test_no_replica_si_la_diferencia_pasa_el_umbral_aunque_el_orden_se_sostenga():
    a, b, sa, sb = circuitos(15, 0.0)
    b = [x + 0.05 for x in b]  # mismo orden, 0,05 s/vuelta de corrimiento
    r = p5.replication(a, b, sa, sb)
    assert r["spearman"] == pytest.approx(1.0)
    assert r["median_abs_diff"] > p5.MAX_MEDIAN_ABS_DIFF_S
    assert r["replicates"] is False


def test_no_replica_si_el_orden_no_se_sostiene_aunque_la_diferencia_sea_chica():
    """Es el caso real de este proyecto: diferencia chica, pero el orden cambia."""
    rng = random.Random(2)
    a = [0.05 + rng.gauss(0, 0.005) for _ in range(19)]
    b = [0.05 + rng.gauss(0, 0.005) for _ in range(19)]  # independientes
    r = p5.replication(a, b, [0.005] * 19, [0.005] * 19)
    assert r["median_abs_diff"] <= p5.MAX_MEDIAN_ABS_DIFF_S
    assert r["spearman"] < p5.MIN_SPEARMAN
    assert r["replicates"] is False


def test_con_pocos_circuitos_no_se_puede_decir_y_se_trata_como_que_no_replica():
    a, b, sa, sb = circuitos(7, 0.0)
    r = p5.replication(a, b, sa, sb)
    assert r["spearman"] == pytest.approx(1.0)
    assert r["enough_circuits"] is False
    assert r["replicates"] is False


def test_el_ruido_esperable_es_la_raiz_de_la_suma_de_cuadrados():
    r = p5.replication([0.1, 0.2, 0.3], [0.1, 0.2, 0.3], [0.03] * 3, [0.04] * 3)
    assert r["noise"] == pytest.approx(0.05)


def test_tasa_general_y_de_circuito_con_respuesta_conocida():
    media, sd = p5.general_rate([0.04, 0.05, 0.06])
    assert media == pytest.approx(0.05)
    assert sd == pytest.approx(0.01)  # desvío muestral, no error de la media
    m, se = p5.circuit_rate([0.04, 0.06], [0.003, 0.004])
    assert m == pytest.approx(0.05)
    assert se == pytest.approx(0.005 / 2)  # √(0,003² + 0,004²) / 2


# --- el contraste (criterio P5-7) -----------------------------------------------------------------
@pytest.mark.parametrize(
    ("usados", "esperado"),
    [
        (["MEDIUM", "HARD"], True),
        (["HARD", "HARD"], False),
        (["SOFT"], False),
        (["MEDIUM", None, "MEDIUM"], False),
        (["INTERMEDIATE", "HARD"], False),
        (["SOFT", "MEDIUM", "HARD"], True),
    ],
)
def test_cumplio_con_dos_compuestos_secos_distintos(usados, esperado):
    assert p5.two_compounds_used(usados) is esperado


T0 = datetime(2025, 6, 1, 14, 0, 0)


def vueltas(inicio: int, hasta: int, dur: float = 80.0):
    return [(n, T0 + timedelta(seconds=dur * (n - 1)), dur) for n in range(inicio, hasta + 1)]


def test_situacion_de_un_piloto_con_goma_usada():
    stints = [(1, "MEDIUM", 1, 20, 0), (2, "HARD", 21, 57, 3)]
    # 14:35:00 son 2100 s: la vuelta 27 arranca a los 2080 s
    s = p5.state_at(T0 + timedelta(seconds=2100), vueltas(1, 57), stints)
    assert s["lap"] == 27
    assert s["age"] == 3 + (27 - 21)  # arrancó con 3 vueltas encima
    assert s["compound"] == "HARD"
    assert s["used"] == ["MEDIUM", "HARD"]


def test_un_piloto_que_ya_abandono_no_es_un_caso():
    laps = vueltas(1, 10) + [(11, T0 + timedelta(seconds=800), None)]
    assert p5.state_at(T0 + timedelta(seconds=850), laps, [(1, "HARD", 1, 99, 0)]) is None
    assert p5.state_at(T0 - timedelta(seconds=5), laps, [(1, "HARD", 1, 99, 0)]) is None


def test_las_vueltas_sin_hora_de_inicio_se_ignoran():
    laps = [(1, None, 80.0)] + vueltas(2, 10)
    s = p5.state_at(T0 + timedelta(seconds=200), laps, [(1, "HARD", 1, 99, 0)])
    assert s is not None and s["lap"] == 3


def test_tabla_de_contraste_cuenta_cada_cruce():
    t = p5.contrast_table(
        [
            ("virtual", p5.NO_CONVIENE, False),
            ("virtual", p5.NO_CONVIENE, False),
            ("virtual", p5.INDECISO, True),
            ("auto de seguridad", p5.CONVIENE, True),
        ]
    )
    assert t["virtual"][f"{p5.NO_CONVIENE}|siguió"] == 2
    assert t["virtual"][f"{p5.INDECISO}|paró"] == 1
    assert t["auto de seguridad"][f"{p5.CONVIENE}|paró"] == 1


def test_el_limite_de_edad_es_el_percentil_95():
    assert p5.age_limit(list(range(1, 101))) == pytest.approx(95, abs=1)


def test_los_sorteos_de_p1_estan_cerca_de_la_mediana_y_usan_la_semilla():
    valores = [20.0 + 0.1 * i for i in range(21)]
    d = p5.resampled_median_draws(valores, n=500, seed=4)
    assert 20.5 < sum(d) / len(d) < 21.5
    assert d == p5.resampled_median_draws(valores, n=500, seed=4)
    por_carrera = [[20.0, 21.0], [22.0, 23.0], [21.0, 22.0]]
    assert len(p5.cluster_median_draws(por_carrera, n=100, seed=1)) == 100
