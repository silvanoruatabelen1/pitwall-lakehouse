"""P1: intervalos por remuestreo y replicabilidad entre años. Sin red ni Spark."""

from __future__ import annotations

import pytest

from pitwall.p1 import (
    SEED,
    cluster_median_ci,
    is_fragile,
    median_ci,
    replicability,
    spearman,
    spearman_ci,
)


def test_la_semilla_fija_el_intervalo():
    """Con la misma entrada, el mismo intervalo: la evidencia se puede volver a comprobar."""
    values = [20.0, 21.5, 22.0, 22.6, 23.1, 24.0, 25.5]
    assert median_ci(values) == median_ci(values)
    # Con pocos valores distintos los extremos caen siempre en los mismos, así que para ver que la
    # semilla importa hace falta una muestra con más valores donde caer.
    muchos = [20.0 + i * 0.03 for i in range(300)]
    assert median_ci(muchos) == median_ci(muchos)
    assert median_ci(muchos, seed=SEED + 1) != median_ci(muchos)


def test_el_intervalo_contiene_la_mediana_y_es_mas_angosto_con_mas_datos():
    pocos = median_ci([20.0, 22.0, 24.0, 26.0])
    muchos = median_ci([22.0 + 0.1 * (i % 40) for i in range(400)])
    assert pocos is not None and muchos is not None
    for mediana, lo, hi in (pocos, muchos):
        assert lo <= mediana <= hi
    assert (muchos[2] - muchos[1]) < (pocos[2] - pocos[1])


def test_sin_datos_suficientes_no_hay_intervalo():
    """Con un solo valor el remuestreo devuelve ese valor: un intervalo de ancho cero mentiría."""
    assert median_ci([]) is None
    assert median_ci([22.0]) is None
    assert median_ci([22.0, 23.0]) is not None


def test_los_nulos_no_entran_en_el_intervalo():
    assert median_ci([22.0, None, 23.0]) == median_ci([22.0, 23.0])


def test_el_remuestreo_por_conglomerados_da_un_intervalo_mas_ancho():
    """Con las paradas en pocas carreras, remuestrear carreras reconoce más incertidumbre.

    Las mismas 40 paradas: sueltas parecen 40 observaciones independientes; agrupadas en 4 carreras
    de ritmos distintos, son 4 unidades. El intervalo por conglomerados tiene que ser más ancho.
    """
    carreras = [[20.0] * 10, [22.0] * 10, [24.0] * 10, [26.0] * 10]
    sueltas = [v for c in carreras for v in c]
    por_parada = median_ci(sueltas)
    por_carrera = cluster_median_ci(carreras)
    assert por_parada is not None and por_carrera is not None
    assert (por_carrera[2] - por_carrera[1]) > (por_parada[2] - por_parada[1])


def test_el_conglomerado_necesita_al_menos_dos_carreras():
    """Es el caso de un circuito: con una carrera no hay nada que remuestrear entre carreras."""
    assert cluster_median_ci([[22.0, 23.0, 24.0]]) is None
    assert cluster_median_ci([]) is None
    assert cluster_median_ci([[22.0], [23.0]]) is not None


def test_spearman_mira_el_orden_y_no_los_valores():
    xs = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert spearman(xs, [10.0, 20.0, 30.0, 40.0, 50.0]) == pytest.approx(1.0)
    assert spearman(xs, [1.0, 4.0, 9.0, 16.0, 25.0]) == pytest.approx(1.0)
    assert spearman(xs, [5.0, 4.0, 3.0, 2.0, 1.0]) == pytest.approx(-1.0)


def test_spearman_promedia_los_empates():
    assert spearman([1.0, 2.0, 2.0, 3.0], [1.0, 2.0, 2.0, 3.0]) == pytest.approx(1.0)


def test_spearman_sin_pares_suficientes_o_sin_variación():
    assert spearman([1.0, 2.0], [1.0, 2.0]) is None
    assert spearman([1.0, 1.0, 1.0], [1.0, 2.0, 3.0]) is None
    with pytest.raises(ValueError):
        spearman([1.0, 2.0], [1.0])


def test_el_intervalo_del_spearman_contiene_el_valor_y_usa_la_semilla():
    """El par (un circuito) es la unidad que se remuestrea, no la parada."""
    # El orden tiene que estar algo desarmado: con un orden perfecto el remuestreo da 1,0 siempre
    # y el intervalo no distinguiría una semilla de otra.
    uno = [18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0]
    otro = [19.0, 24.0, 21.0, 30.0, 25.0, 23.0, 28.0]
    out = spearman_ci(uno, otro)
    assert out is not None
    rho, lo, hi = out
    assert rho == pytest.approx(spearman(uno, otro))
    assert lo <= rho <= hi
    assert spearman_ci(uno, otro) == out
    assert spearman_ci(uno, otro, seed=SEED + 1) != out


def test_el_intervalo_del_spearman_es_mas_angosto_con_mas_circuitos():
    """Con pocos circuitos el intervalo tiene que reconocer que casi no se sabe nada."""
    pocos_x = [1.0, 2.0, 3.0, 4.0]
    pocos_y = [1.0, 3.0, 2.0, 4.0]
    muchos_x = [float(i) for i in range(40)]
    muchos_y = [float(i) + (1.0 if i % 2 else -1.0) for i in range(40)]
    a, b = spearman_ci(pocos_x, pocos_y), spearman_ci(muchos_x, muchos_y)
    assert a is not None and b is not None
    assert (b[2] - b[1]) < (a[2] - a[1])


def test_el_intervalo_del_spearman_sin_correlacion_definida():
    assert spearman_ci([1.0, 1.0, 1.0], [1.0, 2.0, 3.0]) is None
    assert spearman_ci([1.0, 2.0], [1.0, 2.0]) is None
    with pytest.raises(ValueError):
        spearman_ci([1.0, 2.0], [1.0])


def test_replica_cuando_las_dos_condiciones_se_cumplen():
    uno = [18.0, 20.0, 22.0, 24.0, 26.0]
    otro = [18.5, 20.4, 22.3, 24.2, 26.1]
    out = replicability(uno, otro, max_median_abs_diff=1.5, min_spearman=0.6)
    assert out["replicates"] is True
    assert out["median_abs_diff_s"] == pytest.approx(0.3)
    assert out["spearman"] == pytest.approx(1.0)


def test_no_replica_si_el_orden_se_mantiene_pero_las_diferencias_son_grandes():
    """Las dos condiciones hacen falta: un desplazamiento parejo conserva el orden y falla."""
    uno = [18.0, 20.0, 22.0, 24.0, 26.0]
    otro = [v + 5.0 for v in uno]
    out = replicability(uno, otro, max_median_abs_diff=1.5, min_spearman=0.6)
    assert out["spearman"] == pytest.approx(1.0)
    assert out["median_abs_diff_s"] == pytest.approx(5.0)
    assert out["replicates"] is False


def test_no_replica_si_las_diferencias_son_chicas_pero_el_orden_se_da_vuelta():
    uno = [22.0, 22.2, 22.4, 22.6, 22.8]
    otro = [22.8, 22.6, 22.4, 22.2, 22.0]
    out = replicability(uno, otro, max_median_abs_diff=1.5, min_spearman=0.6)
    assert out["median_abs_diff_s"] <= 1.5
    assert out["spearman"] == pytest.approx(-1.0)
    assert out["replicates"] is False


def test_replicabilidad_exige_listas_del_mismo_largo():
    with pytest.raises(ValueError):
        replicability([1.0, 2.0], [1.0], max_median_abs_diff=1.5, min_spearman=0.6)


@pytest.mark.parametrize(
    ("n_first", "n_second", "diff", "fragile"),
    [
        (30, 30, 0.5, False),
        (30, 0, None, True),  # un solo año
        (9, 30, 0.5, True),  # menos de 10 en un año
        (30, 9, 0.5, True),
        (30, 30, 2.5, True),  # más de 2 s entre años
        (30, 30, -2.5, True),
        (30, 30, 2.0, False),  # el límite no es frágil
    ],
)
def test_criterio_de_fragilidad(n_first, n_second, diff, fragile):
    assert is_fragile(n_first, n_second, diff) is fragile
