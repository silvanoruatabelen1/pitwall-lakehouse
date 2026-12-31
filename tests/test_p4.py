"""P4: pérdida bajo neutralización y ahorro. Sin red ni Spark; los números están puestos a mano."""

from __future__ import annotations

import pytest

from pitwall import p4

SESION = 100


def parada(driver=1, lap=10, regime="SAFETY_CAR", **kw):
    base = {
        "session_key": SESION,
        "driver_number": driver,
        "lap_number": lap,
        "season": 2025,
        "circuit_short_name": "Imola",
        "is_valid": True,
        "race_is_wet": False,
        "under_red": False,
        "neutralization_window": regime,
        "neutralization_at_entry": regime,
        "in_lap_duration": 130.0,
        "out_lap_duration": 130.0,
        "period_start": "2025-05-01T13:00:00Z",
    }
    base.update(kw)
    return base


def vueltas(pilotos: dict[int, tuple[float, float]], lap=10, salida: set[int] | None = None):
    """`{piloto: (duración de lap, duración de lap+1)}` → el diccionario que usa p4."""
    out = {}
    for d, (a, b) in pilotos.items():
        out[(SESION, d, lap)] = (a, False)
        out[(SESION, d, lap + 1)] = (b, d in (salida or set()))
    return out


# --- pérdida con respuesta conocida (criterio P4-A) ---------------------------------------------
def test_perdida_con_respuesta_conocida():
    """El que paró hizo 130 + 130 = 260. Los tres de referencia: 200, 210 y 220 → mediana 210."""
    laps = vueltas({1: (130, 130), 2: (100, 100), 3: (105, 105), 4: (110, 110)})
    perdidas, descartes = p4.stop_losses([parada()], laps)
    assert not descartes
    assert len(perdidas) == 1
    assert perdidas[0]["loss"] == pytest.approx(260.0 - 210.0)
    assert perdidas[0]["n_refs"] == 3


def test_con_menos_de_tres_referencias_la_parada_se_descarta_y_se_cuenta():
    laps = vueltas({1: (130, 130), 2: (100, 100), 3: (105, 105)})  # sólo 2 referencias
    perdidas, descartes = p4.stop_losses([parada()], laps)
    assert perdidas == []
    assert descartes["menos_de_3_referencias"] == 1


def test_quien_paro_en_esas_dos_vueltas_no_sirve_de_referencia():
    laps = vueltas({1: (130, 130), 2: (100, 100), 3: (105, 105), 4: (110, 110), 5: (300, 300)})
    # el piloto 5 paró en la vuelta siguiente: su vuelta de salida está contaminada
    todas = [parada(), parada(driver=5, lap=11)]
    perdidas, _ = p4.stop_losses(todas, laps)
    primera = next(x for x in perdidas if x["driver_number"] == 1)
    assert primera["n_refs"] == 3  # el 5 no cuenta
    assert primera["loss"] == pytest.approx(50.0)


def test_una_parada_invalida_igual_saca_al_piloto_de_las_referencias():
    laps = vueltas({1: (130, 130), 2: (100, 100), 3: (105, 105), 4: (110, 110), 5: (400, 400)})
    todas = [parada(), parada(driver=5, is_valid=False)]
    perdidas, _ = p4.stop_losses(todas, laps)
    assert len(perdidas) == 1  # la del 5 no es usable, pero tampoco ensucia la referencia
    assert perdidas[0]["loss"] == pytest.approx(50.0)


def test_una_vuelta_de_salida_de_boxes_no_sirve_de_referencia():
    laps = vueltas({1: (130, 130), 2: (100, 100), 3: (105, 105), 4: (110, 110)}, salida={4})
    perdidas, descartes = p4.stop_losses([parada()], laps)
    assert perdidas == []
    assert descartes["menos_de_3_referencias"] == 1


def test_una_vuelta_sin_duracion_no_sirve_de_referencia():
    laps = vueltas({1: (130, 130), 2: (100, 100), 3: (105, 105), 4: (110, 110)})
    laps[(SESION, 4, 11)] = (None, False)
    perdidas, _ = p4.stop_losses([parada()], laps)
    assert perdidas == []


def test_la_perdida_puede_dar_negativa_y_no_se_oculta():
    """Si la referencia sigue detrás del auto de seguridad y el que paró ya salió a ritmo libre."""
    laps = vueltas({1: (130, 90), 2: (125, 125), 3: (126, 126), 4: (127, 127)})
    perdidas, _ = p4.stop_losses([parada(in_lap_duration=130.0, out_lap_duration=90.0)], laps)
    assert perdidas[0]["loss"] < 0


# --- qué paradas entran (criterios P4-2b y P4-6) ------------------------------------------------
@pytest.mark.parametrize(
    ("cambios", "esperado"),
    [
        ({}, True),
        ({"neutralization_at_entry": "VIRTUAL_SAFETY_CAR"}, True),
        ({"neutralization_at_entry": "GREEN"}, False),  # la ventana tocaba, pero entró en verde
        ({"neutralization_at_entry": "RED_FLAG"}, False),
        ({"neutralization_window": "RED_FLAG"}, False),
        ({"under_red": True}, False),
        ({"race_is_wet": True}, False),
        ({"is_valid": False}, False),
    ],
)
def test_que_paradas_son_usables(cambios, esperado):
    assert p4.is_usable(parada(**cambios)) is esperado


# --- la cifra de P1 a la que se compara (criterio P4-B) -----------------------------------------
def test_p1_es_la_mediana_agrupada_salvo_singapore_y_zandvoort():
    assert p4.p1_key("Imola", 2025) == ("Imola", None)
    assert p4.p1_key("Singapore", 2025) == ("Singapore", 2025)
    assert p4.p1_key("Zandvoort", 2024) == ("Zandvoort", 2024)
    # 2026 aparte: otro reglamento, siempre por año
    assert p4.p1_key("Imola", 2026, pooled_seasons=False) == ("Imola", 2026)


def test_las_muestras_de_p1_se_agrupan_con_esa_clave():
    main = [
        {"circuit_short_name": "Imola", "season": 2024, "pit_loss_s": 28.0},
        {"circuit_short_name": "Imola", "season": 2025, "pit_loss_s": 29.0},
        {"circuit_short_name": "Singapore", "season": 2024, "pit_loss_s": 30.0},
        {"circuit_short_name": "Singapore", "season": 2025, "pit_loss_s": 23.0},
    ]
    p1 = p4.p1_samples(main)
    assert p1[("Imola", None)] == [28.0, 29.0]
    assert p1[("Singapore", 2024)] == [30.0]
    assert p1[("Singapore", 2025)] == [23.0]


def carrera(session, n_stops, loss, key=("Imola", None), regime="SAFETY_CAR"):
    return {
        "session_key": session,
        "regime": regime,
        "circuit": key[0],
        "season": 2025,
        "key": key,
        "n_stops": n_stops,
        "loss_median": loss,
        "periods": {(session, i) for i in range(max(1, n_stops // 3))},
    }


def test_sin_diez_paradas_de_p1_la_carrera_sale_y_no_hay_plan_b():
    p1 = {("Imola", None): [22.0] * 10, ("Lusail", None): [27.0] * 9}
    ok, sin = p4.with_p1([carrera(1, 5, 10.0), carrera(2, 5, 10.0, key=("Lusail", None))], p1)
    assert [r["session_key"] for r in ok] == [1]
    assert [r["session_key"] for r in sin] == [2]
    assert ok[0]["saving"] == pytest.approx(22.0 - 10.0)


def test_circuito_sin_ninguna_cifra_de_p1_tambien_sale():
    ok, sin = p4.with_p1([carrera(1, 5, 10.0, key=("Kuala Lumpur", None))], {})
    assert ok == [] and len(sin) == 1


# --- resumen por carrera y entre carreras (criterio P4-C) ---------------------------------------
def test_el_ahorro_es_p1_menos_la_perdida_neutralizada():
    p1 = {("Imola", None): [20.0] * 12}
    (r,), _ = p4.with_p1([carrera(1, 4, 8.0)], p1)
    assert r["saving"] == pytest.approx(12.0)


def test_una_carrera_con_muchas_paradas_no_manda_sobre_las_demas():
    """Carrera A: 40 paradas con pérdida 5; B: 1 parada con 15; C: 1 con 15. P1 = 20.

    Por carrera: ahorros 15, 5 y 5 → mediana 5. Juntando paradas la mediana de la pérdida sería 5 y
    el ahorro 15: la bolsa deja que la carrera grande decida. El criterio P4-9 pide lo primero.
    """
    p1 = {("Imola", None): [20.0] * 12}
    ok, _ = p4.with_p1([carrera(1, 40, 5.0), carrera(2, 1, 15.0), carrera(3, 1, 15.0)], p1)
    resumen = p4.summarize(ok, p1, reps=200)
    assert resumen["saving_median"] == pytest.approx(5.0)
    assert resumen["n_stops"] == 42


def test_el_intervalo_usa_la_semilla():
    p1 = {("Imola", None): [20.0 + 0.1 * i for i in range(12)]}
    carreras = [carrera(i, 5, 8.0 + i) for i in range(8)]
    ok, _ = p4.with_p1(carreras, p1)
    assert p4.summarize(ok, p1, reps=300) == p4.summarize(ok, p1, reps=300)
    assert p4.saving_draws(ok, p1, 50, seed=1) != p4.saving_draws(ok, p1, 50, seed=2)


def test_la_incertidumbre_de_p1_ensancha_el_intervalo():
    """Con las mismas pérdidas, un P1 disperso da un intervalo más ancho que uno exacto."""
    carreras = [carrera(i, 5, 10.0) for i in range(6)]
    exacta = {("Imola", None): [22.0] * 12}
    dispersa = {("Imola", None): [16.0, 28.0] * 6}
    a, _ = p4.with_p1(carreras, exacta)
    b, _ = p4.with_p1(carreras, dispersa)
    lo_a, hi_a = p4.interval(p4.saving_draws(a, exacta, 500))
    lo_b, hi_b = p4.interval(p4.saving_draws(b, dispersa, 500))
    assert hi_a - lo_a == pytest.approx(0.0)
    assert hi_b - lo_b > 3.0


def test_sin_carreras_no_hay_sorteos():
    assert p4.saving_draws([], {}) == []
    assert p4.summarize([], {}) == {"n_races": 0}


# --- P4-3 completo (criterio P4-D) --------------------------------------------------------------
def test_p43_pide_las_tres_condiciones_a_la_vez():
    def carreras(n_carreras, paradas_cada_una, periodos_cada_una):
        return [
            {
                "session_key": i,
                "n_stops": paradas_cada_una,
                "periods": {(i, p) for p in range(periodos_cada_una)},
            }
            for i in range(n_carreras)
        ]

    assert p4.meets_p43(carreras(3, 10, 2))["ok"] is True  # 30 paradas, 6 períodos, 3 carreras
    assert p4.meets_p43(carreras(3, 9, 2))["ok"] is False  # 27 paradas
    assert p4.meets_p43(carreras(3, 10, 1))["ok"] is False  # 3 períodos
    assert p4.meets_p43(carreras(2, 20, 4))["ok"] is False  # 2 carreras
    assert p4.meets_p43([]) == {"stops": 0, "periods": 0, "races": 0, "ok": False}


def test_por_carrera_agrupa_regimenes_por_separado():
    perdidas = [
        {
            "session_key": 1,
            "regime": "SAFETY_CAR",
            "circuit": "Imola",
            "season": 2025,
            "loss": 10.0,
            "period": (1, "a"),
        },
        {
            "session_key": 1,
            "regime": "SAFETY_CAR",
            "circuit": "Imola",
            "season": 2025,
            "loss": 14.0,
            "period": (1, "a"),
        },
        {
            "session_key": 1,
            "regime": "VIRTUAL_SAFETY_CAR",
            "circuit": "Imola",
            "season": 2025,
            "loss": 20.0,
            "period": (1, "b"),
        },
    ]
    filas = p4.by_race(perdidas)
    assert len(filas) == 2  # una por carrera y régimen: nunca agregados
    sc = next(f for f in filas if f["regime"] == "SAFETY_CAR")
    assert sc["loss_median"] == pytest.approx(12.0)
    assert sc["n_stops"] == 2
