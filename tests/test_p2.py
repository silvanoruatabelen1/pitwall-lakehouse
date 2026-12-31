"""P2: que el ajuste recupere coeficientes conocidos antes de tocar datos reales (criterio P2-9).

Sin red ni Spark. Los datos son sintéticos y los coeficientes están puestos a mano, así que acá se
comprueba el código, no la física de la Fórmula 1.
"""

from __future__ import annotations

import random

import pytest

# El job `quality` del CI instala sólo `requirements-dev.txt`: sin esto, importar el módulo rompería
# la recolección de todos los tests, aunque la marca `analysis` los deseleccione. En el job
# `analysis` el paso «Versiones» importa las dos librerías antes de correr pytest, así que una
# omisión silenciosa no puede dejar ese job en verde.
pytest.importorskip("numpy")
pytest.importorskip("statsmodels")

from pitwall.p2 import (  # noqa: E402
    MIN_INDEPENDENT_VARIATION,
    SEED,
    CompoundFit,
    Lap,
    RaceFit,
    compound_order_holds,
    filter_slow_laps,
    fit_race,
    fit_race_common,
    independent_variation,
    lap_coefficient_summary,
    summarize_by_compound,
    tolerances,
)

# numpy y statsmodels no están en el entorno del job `quality` del CI: van en un job propio.
pytestmark = pytest.mark.analysis


# Coeficientes conocidos de la carrera sintética, en segundos.
BASE = {1: 90.0, 11: 90.4, 16: 90.8, 44: 91.2, 55: 91.6}
PENDIENTE = {"SOFT": 0.100, "MEDIUM": 0.060, "HARD": 0.030}
VUELTA = -0.050  # combustible + evolución de la pista: negativo, como se espera
RUIDO = 0.05


def carrera_sintetica(
    seed: int = 7,
    pendientes: dict[str, float] | None = None,
    vuelta: float = VUELTA,
    ruido: float = RUIDO,
) -> list[Lap]:
    """Tres stints por piloto, de compuestos distintos, con los coeficientes de arriba.

    Los stints arrancan en vueltas distintas según el piloto para que la edad no sea una función
    exacta del número de vuelta: si lo fuera, el modelo no podría separarlas, que es justo lo que
    comprueba `test_el_modelo_avisa_cuando_no_puede_separar_edad_y_vuelta`.
    """
    pendientes = pendientes or PENDIENTE
    rng = random.Random(seed)
    laps: list[Lap] = []
    for i, (driver, base) in enumerate(BASE.items()):
        corte1, corte2 = 18 + i * 2, 38 + i * 2
        tramos = [
            ("SOFT", 2, corte1, 1),
            ("MEDIUM", corte1 + 1, corte2, 2),
            ("HARD", corte2 + 1, 56, 3),
        ]
        for compuesto, desde, hasta, stint in tramos:
            for n, lap_number in enumerate(range(desde, hasta + 1)):
                laps.append(
                    Lap(
                        driver=driver,
                        lap_number=lap_number,
                        stint=stint,
                        compound=compuesto,
                        tyre_age=float(n),
                        lap_duration=(
                            base
                            + vuelta * lap_number
                            + pendientes[compuesto] * n
                            + rng.gauss(0.0, ruido)
                        ),
                    )
                )
    return laps


def test_recupera_las_pendientes_conocidas_de_cada_compuesto():
    """P2-9: si no devuelve los coeficientes puestos a mano, el código está mal y no se usa."""
    ajuste = fit_race(carrera_sintetica())
    assert ajuste.estimable, ajuste.reason
    for compuesto, esperado in PENDIENTE.items():
        f = ajuste.compounds[compuesto]
        assert f.estimable, f.reason
        assert f.ci_low is not None and f.ci_high is not None
        assert f.ci_low <= esperado <= f.ci_high, (compuesto, f.slope_s_per_lap, esperado)
        assert f.slope_s_per_lap == pytest.approx(esperado, abs=0.02)


def test_recupera_el_coeficiente_de_vuelta_y_sale_negativo():
    ajuste = fit_race(carrera_sintetica())
    assert ajuste.lap_coef_s == pytest.approx(VUELTA, abs=0.02)
    assert ajuste.lap_coef_s < 0


def test_el_orden_entre_compuestos_sale_del_ajuste_y_no_esta_cableado():
    """Con las pendientes dadas vuelta al revés, el orden tiene que dar falso."""
    normal = summarize_by_compound([fit_race(carrera_sintetica(seed=s)) for s in (1, 2, 3)])
    assert compound_order_holds(normal) is True

    al_reves = {"SOFT": 0.030, "MEDIUM": 0.060, "HARD": 0.100}
    invertido = summarize_by_compound(
        [fit_race(carrera_sintetica(seed=s, pendientes=al_reves)) for s in (1, 2, 3)]
    )
    assert compound_order_holds(invertido) is False


def test_el_orden_es_none_si_falta_un_compuesto():
    assert compound_order_holds({"SOFT": {"mediana_s_por_vuelta": 0.1}}) is None


def carrera_de_un_solo_stint(desplazar: bool) -> list[Lap]:
    """Un stint por piloto, de punta a punta: la edad avanza junto con el número de vuelta.

    Con `desplazar=False` todos arrancan en la misma vuelta; con `desplazar=True`, en vueltas
    distintas. En los dos casos la edad es el número de vuelta menos una constante por piloto, que
    es lo que el efecto fijo ya absorbe.
    """
    rng = random.Random(11)
    laps: list[Lap] = []
    for i, (driver, base) in enumerate(BASE.items()):
        desde = 2 + (i * 3 if desplazar else 0)
        for n, lap_number in enumerate(range(desde, desde + 50)):
            laps.append(
                Lap(
                    driver=driver,
                    lap_number=lap_number,
                    stint=1,
                    compound="MEDIUM",
                    tyre_age=float(n),
                    lap_duration=base + VUELTA * lap_number + 0.06 * n + rng.gauss(0.0, RUIDO),
                )
            )
    return laps


@pytest.mark.parametrize("desplazar", [False, True])
def test_con_un_solo_stint_por_piloto_no_se_estima(desplazar):
    """Con un stint por piloto la edad es el número de vuelta menos una constante por piloto.

    Esa constante ya está dentro del efecto fijo, así que la columna de edad es una combinación
    exacta de la del número de vuelta y las de piloto. **Da igual que arranquen todos juntos o en
    vueltas distintas.** El criterio P2-1 lo corta antes incluso de armar el modelo, por falta de
    pilotos con dos stints, y la variación propia de la edad da cero.
    """
    laps = carrera_de_un_solo_stint(desplazar=desplazar)
    ajuste = fit_race(laps)
    assert ajuste.estimable is False
    assert ajuste.reason is not None and "2 o más stints" in ajuste.reason
    assert ajuste.lap_coef_s is None
    # Exactamente cero salvo error de redondeo: la columna no tiene nada propio.
    assert independent_variation(laps) == pytest.approx(0.0, abs=1e-12)


def test_el_modelo_avisa_cuando_todos_paran_en_la_misma_vuelta():
    """El caso que obliga a la guarda de rango: hay stints de sobra y la edad sigue siendo exacta.

    Si **todos** los pilotos paran en la misma vuelta, la edad es el número de vuelta menos una
    constante *por compuesto*, y esa constante está dentro de las columnas de compuesto. Pasa los
    mínimos de P2-1 (dos stints por piloto, cinco en total) y aun así no se puede estimar. El ajuste
    tiene que **declararlo**, no devolver un coeficiente inventado.
    """
    rng = random.Random(3)
    laps: list[Lap] = []
    for driver, base in BASE.items():
        for compuesto, desde, hasta, stint in (("SOFT", 2, 28, 1), ("MEDIUM", 29, 56, 2)):
            for n, lap_number in enumerate(range(desde, hasta + 1)):
                laps.append(
                    Lap(
                        driver=driver,
                        lap_number=lap_number,
                        stint=stint,
                        compound=compuesto,
                        tyre_age=float(n),
                        lap_duration=base
                        + VUELTA * lap_number
                        + PENDIENTE[compuesto] * n
                        + rng.gauss(0.0, RUIDO),
                    )
                )
    ajuste = fit_race(laps)
    assert ajuste.estimable is False
    assert ajuste.reason is not None and "rango" in ajuste.reason
    assert ajuste.lap_coef_s is None


def test_con_tres_stints_la_variacion_propia_es_baja_y_se_informa_igual():
    """Hallazgo, no fallo: aun con tres stints por piloto la variación propia queda muy por debajo.

    Con tres paradas en vueltas distintas la colinealidad deja de ser exacta y el modelo estima,
    pero la columna del número de vuelta conserva **menos del 5 %** de variación propia y las de
    edad, alrededor del 5 al 10 %. Todo muy por debajo del umbral de 0,30 de P2-3.

    **No se arregla cambiando el umbral ni el modelo.** Lo que corresponde es informarlo: el
    coeficiente de vuelta no se interpreta y los intervalos cargan con la imprecisión. Este test
    fija ese comportamiento para que nadie lo "mejore" sin darse cuenta.
    """
    laps = carrera_sintetica()
    tol = tolerances(laps)
    assert tol["vuelta"] < MIN_INDEPENDENT_VARIATION
    for compuesto in PENDIENTE:
        assert tol[f"edad_{compuesto}"] < MIN_INDEPENDENT_VARIATION

    ajuste = fit_race(laps)
    assert ajuste.estimable is True
    assert ajuste.independent_variation == pytest.approx(tol["vuelta"])
    for compuesto in PENDIENTE:
        assert ajuste.compounds[compuesto].independent_variation == pytest.approx(
            tol[f"edad_{compuesto}"]
        )


def test_aun_con_poca_variacion_propia_los_intervalos_cubren_la_verdad():
    """La imprecisión tiene que estar en el intervalo, no en un número mal puesto.

    Es lo que separa «medido con poca precisión» de «mal calculado»: con tolerancias del 5 % los
    intervalos siguen conteniendo los coeficientes verdaderos.
    """
    ajuste = fit_race(carrera_sintetica(ruido=0.20))
    assert ajuste.estimable is True
    for compuesto, esperado in PENDIENTE.items():
        f = ajuste.compounds[compuesto]
        assert f.ci_low <= esperado <= f.ci_high, (compuesto, f.ci_low, f.ci_high)


def test_la_variacion_propia_es_none_o_vacia_sin_datos():
    assert tolerances([]) == {}
    assert independent_variation([]) is None
    una = Lap(driver=1, lap_number=5, stint=1, compound="SOFT", tyre_age=3.0, lap_duration=90.0)
    assert independent_variation([una, una, una]) is None


def test_un_compuesto_con_pocas_vueltas_se_marca_no_estimable_y_no_se_fuerza():
    laps = carrera_sintetica()
    # Deja sólo 4 vueltas de HARD: por debajo del mínimo declarado.
    duras = [lap for lap in laps if lap.compound == "HARD"][:4]
    recortada = [lap for lap in laps if lap.compound != "HARD"] + duras
    ajuste = fit_race(recortada)
    assert ajuste.estimable is True
    dura = ajuste.compounds["HARD"]
    assert dura.estimable is False
    assert dura.reason is not None and "vueltas" in dura.reason
    assert dura.slope_s_per_lap is None
    # Las otras dos se siguen estimando bien.
    for compuesto in ("SOFT", "MEDIUM"):
        assert ajuste.compounds[compuesto].slope_s_per_lap == pytest.approx(
            PENDIENTE[compuesto], abs=0.03
        )


def test_una_carrera_corta_no_se_estima():
    ajuste = fit_race(carrera_sintetica()[:20])
    assert ajuste.estimable is False
    assert ajuste.reason is not None and "vueltas limpias" in ajuste.reason


def test_el_filtro_del_107_por_ciento_saca_las_lentas_y_es_por_piloto():
    laps = carrera_sintetica()
    lenta = Lap(
        driver=1, lap_number=30, stint=2, compound="MEDIUM", tyre_age=5.0, lap_duration=200.0
    )
    filtradas = filter_slow_laps([*laps, lenta])
    assert lenta not in filtradas
    assert len(filtradas) < len(laps) + 1
    # El techo es el de cada piloto: un piloto lento parejo no pierde todas sus vueltas.
    parejo = [
        Lap(
            driver=99, lap_number=n, stint=1, compound="SOFT", tyre_age=float(n), lap_duration=120.0
        )
        for n in range(2, 20)
    ]
    assert len(filter_slow_laps(parejo)) == len(parejo)


def test_el_resumen_entre_carreras_remuestrea_carreras_y_usa_la_semilla():
    ajustes = [fit_race(carrera_sintetica(seed=s)) for s in range(1, 7)]
    resumen = summarize_by_compound(ajustes)
    for compuesto, esperado in PENDIENTE.items():
        fila = resumen[compuesto]
        assert fila["n_carreras"] == 6
        assert fila["mediana_s_por_vuelta"] == pytest.approx(esperado, abs=0.02)
        # El intervalo de una mediana de 6 valores es angosto y discreto: lo que se exige es que
        # contenga su propia estimación, no que cubra siempre el valor verdadero con 6 carreras.
        assert fila["ci_low"] <= fila["mediana_s_por_vuelta"] <= fila["ci_high"]
    assert summarize_by_compound(ajustes) == resumen


def test_el_resumen_del_coeficiente_de_vuelta_cuenta_los_signos():
    ajustes = [fit_race(carrera_sintetica(seed=s)) for s in range(1, 5)]
    resumen = lap_coefficient_summary(ajustes)
    assert resumen["n_carreras"] == 4
    assert resumen["negativas"] == 4
    assert resumen["positivas"] == 0
    assert resumen["mediana_s_por_vuelta"] == pytest.approx(VUELTA, abs=0.02)


def test_la_semilla_cambia_el_intervalo_del_resumen():
    """Con pocas carreras dos semillas pueden coincidir, así que acá se arma un caso con muchas.

    Es el mismo motivo que en `test_la_semilla_fija_el_intervalo` de P1: los extremos del intervalo
    son percentiles de una lista discreta y con seis valores caen siempre en los mismos.
    """
    ajustes = [
        RaceFit(
            n_laps=200,
            n_drivers=5,
            estimable=True,
            lap_coef_s=-0.05,
            compounds={
                "SOFT": CompoundFit("SOFT", 60, 3, estimable=True, slope_s_per_lap=0.08 + i * 0.002)
            },
        )
        for i in range(40)
    ]
    uno = summarize_by_compound(ajustes)
    assert uno == summarize_by_compound(ajustes)
    assert summarize_by_compound(ajustes, seed=SEED + 1) != uno


def test_hacen_falta_pilotos_con_dos_stints():
    """Criterio P2-1: sin pilotos que hayan usado dos compuestos, no hay con qué separar la edad."""
    laps = carrera_sintetica()
    # Deja a cada piloto un solo stint, el primero: quedan 5 stints pero ninguno con dos.
    uno_por_piloto = [lap for lap in laps if lap.stint == 1]
    ajuste = fit_race(uno_por_piloto)
    assert ajuste.estimable is False
    assert ajuste.reason is not None and "2 o más stints" in ajuste.reason


def test_una_carrera_con_pocos_stints_no_se_estima():
    laps = [lap for lap in carrera_sintetica() if lap.driver in (1, 11) and lap.stint <= 2]
    ajuste = fit_race(laps)
    assert ajuste.estimable is False
    assert ajuste.reason is not None and "stints" in ajuste.reason


# --- variante posterior al resultado de P2: una pendiente de edad común (criterio P5-R1) ----------
def carrera_pendiente_comun(seed: int = 7, pendiente: float = 0.05) -> list[Lap]:
    """Como `carrera_sintetica`, pero **los tres compuestos degradan igual** y cada uno tiene su
    propio nivel: lo que la variante tiene que recuperar."""
    niveles = {"SOFT": -0.4, "MEDIUM": 0.0, "HARD": 0.3}
    rng = random.Random(seed)
    laps = []
    for i, (driver, base) in enumerate(BASE.items()):
        corte1, corte2 = 18 + i * 2, 38 + i * 2
        for compuesto, desde, hasta, stint in [
            ("SOFT", 2, corte1, 1),
            ("MEDIUM", corte1 + 1, corte2, 2),
            ("HARD", corte2 + 1, 56, 3),
        ]:
            for n, lap_number in enumerate(range(desde, hasta + 1)):
                laps.append(
                    Lap(
                        driver=driver,
                        lap_number=lap_number,
                        stint=stint,
                        compound=compuesto,
                        tyre_age=float(n),
                        lap_duration=base
                        + VUELTA * lap_number
                        + niveles[compuesto]
                        + pendiente * n
                        + rng.gauss(0.0, RUIDO),
                    )
                )
    return laps


def test_la_variante_comun_recupera_la_pendiente_y_los_niveles_no_la_sesgan():
    ajuste = fit_race_common(carrera_pendiente_comun())
    assert ajuste.estimable, ajuste.reason
    assert ajuste.slope_s_per_lap == pytest.approx(0.05, abs=0.015)
    assert (
        ajuste.slope_s_per_lap - 2 * ajuste.std_error
        <= 0.05
        <= (ajuste.slope_s_per_lap + 2 * ajuste.std_error)
    )
    assert ajuste.lap_coef_s == pytest.approx(VUELTA, abs=0.02)


def test_con_pendientes_distintas_la_comun_queda_entre_la_menor_y_la_mayor():
    """No es el promedio exacto, pero tiene que caer entre las pendientes que se pusieron."""
    ajuste = fit_race_common(carrera_sintetica())
    assert min(PENDIENTE.values()) < ajuste.slope_s_per_lap < max(PENDIENTE.values())


def test_la_variante_comun_respeta_los_mismos_minimos_de_carrera():
    assert not fit_race_common(carrera_pendiente_comun()[:30]).estimable
    un_stint = [lap for lap in carrera_pendiente_comun() if lap.stint == 1]
    assert fit_race_common(un_stint).reason is not None


def test_la_variante_comun_informa_la_variacion_propia_de_la_edad():
    ajuste = fit_race_common(carrera_pendiente_comun())
    assert ajuste.independent_variation is not None
    assert 0.0 < ajuste.independent_variation < 1.0
