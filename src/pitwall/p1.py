"""P1, pérdida en boxes: intervalos y replicabilidad entre años.

Las medianas salen de SQL (`fct_pit_loss` y `agg_pit_loss`); acá vive lo que SQL no hace bien:
intervalos por remuestreo e inferencia entre años. Funciones puras, sin red ni Spark: reciben
listas de números y devuelven números, así que se prueban sin Databricks.

Dos remuestreos distintos, porque las unidades son distintas (criterios P1-1b y P1-1c de
`evidence/s7/paso0.md`):

- `median_ci`: remuestrea **paradas** dentro de una carrera. Cada circuito corre **una vez por
  temporada** (medido: máximo 1 en las tres temporadas), así que el intervalo de un circuito en un
  año mide la variación **dentro de esa carrera** y no entre años. Quien lo publique tiene que
  rotularlo así.
- `cluster_median_ci`: remuestrea **carreras** enteras, con todas sus paradas. Es el que corresponde
  para la cifra global, donde hay 42 carreras y no 2: las paradas de una misma carrera comparten
  pista, clima y estrategia, así que la carrera es la unidad que se repite.

`SEED` fija el resultado: con la misma entrada, los mismos intervalos. Sin eso la evidencia no se
puede volver a comprobar.

**Sólo biblioteca estándar, a propósito.** Con `random` y `statistics` alcanza, y así esto corre tal
cual en el CI y en serverless sin instalar nada: en Free Edition la instalación desde PyPI
depende de una lista de dominios que no está publicada (ver `evidence/s7/p1.md`). Una
dependencia que no hace falta es un riesgo que no hace falta.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from statistics import median

SEED = 20260730
REPS = 2000
CI = 0.95


def median_ci(
    values: Sequence[float], reps: int = REPS, seed: int = SEED, ci: float = CI
) -> tuple[float, float, float] | None:
    """Mediana e intervalo por remuestreo de los propios valores.

    Devuelve (mediana, extremo bajo, extremo alto), o None con menos de 2 valores: con uno solo el
    remuestreo devuelve siempre ese valor y un intervalo de ancho cero mentiría.
    """
    data = [float(v) for v in values if v is not None]
    if len(data) < 2:
        return None
    rng = random.Random(seed)
    medians = sorted(median(rng.choices(data, k=len(data))) for _ in range(reps))
    lo, hi = _quantiles(medians, ci)
    return median(data), lo, hi


def cluster_median_ci(
    clusters: Sequence[Sequence[float]], reps: int = REPS, seed: int = SEED, ci: float = CI
) -> tuple[float, float, float] | None:
    """Igual, pero la unidad que se remuestrea es el conglomerado entero, no el valor suelto.

    `clusters` es una lista de listas: cada una, las paradas de una carrera. Se sortean carreras con
    reposición y se juntan todas sus paradas antes de sacar la mediana.
    """
    groups = [[float(v) for v in c if v is not None] for c in clusters]
    groups = [g for g in groups if g]
    if len(groups) < 2:
        return None
    rng = random.Random(seed)
    everything = [v for g in groups for v in g]
    medians = []
    for _ in range(reps):
        picked = rng.choices(groups, k=len(groups))
        medians.append(median([v for g in picked for v in g]))
    medians.sort()
    lo, hi = _quantiles(medians, ci)
    return median(everything), lo, hi


def _quantiles(ordered: Sequence[float], ci: float) -> tuple[float, float]:
    """Extremos del intervalo por percentiles, sobre una lista ya ordenada."""
    last = len(ordered) - 1
    low = ordered[max(0, min(last, round((1 - ci) / 2 * last)))]
    high = ordered[max(0, min(last, round((1 - (1 - ci) / 2) * last)))]
    return low, high


def _ranks(values: Sequence[float]) -> list[float]:
    """Rangos con empates promediados, que es lo que pide Spearman."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    for position, index in enumerate(order, start=1):
        ranks[index] = float(position)
    seen: dict[float, list[int]] = {}
    for index, value in enumerate(values):
        seen.setdefault(value, []).append(index)
    for indexes in seen.values():
        if len(indexes) > 1:
            shared = sum(ranks[i] for i in indexes) / len(indexes)
            for i in indexes:
                ranks[i] = shared
    return ranks


def spearman(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    """Correlación de Spearman: Pearson sobre los rangos.

    Compara el **orden** de los circuitos y no los valores, así que una cifra rara de un circuito no
    la arrastra. None con menos de 3 pares o si un lado no varía (correlación indefinida).
    """
    x = [float(v) for v in xs]
    y = [float(v) for v in ys]
    if len(x) != len(y):
        raise ValueError("spearman: las dos listas tienen que medir lo mismo")
    if len(x) < 3:
        return None
    rx, ry = _ranks(x), _ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    dx = [a - mx for a in rx]
    dy = [b - my for b in ry]
    sxx = sum(a * a for a in dx)
    syy = sum(b * b for b in dy)
    if sxx == 0 or syy == 0:
        return None
    return sum(a * b for a, b in zip(dx, dy, strict=True)) / (sxx * syy) ** 0.5


def spearman_ci(
    xs: Sequence[float],
    ys: Sequence[float],
    reps: int = REPS,
    seed: int = SEED,
    ci: float = CI,
) -> tuple[float, float, float] | None:
    """Spearman con intervalo, remuestreando los **pares** (un par = un circuito).

    La unidad que se repite acá es el circuito, no la parada: la correlación se calcula sobre 15
    circuitos, así que el intervalo tiene que decir cuánto se movería con otros 15. Devuelve
    (rho, extremo bajo, extremo alto), o None si no hay rho sobre los datos originales.

    Los remuestreos degenerados (un lado sin variación, por ejemplo si sale el mismo circuito 15
    veces) no tienen Spearman definido y se descartan en vez de contarse como cero.
    """
    if len(xs) != len(ys):
        raise ValueError("spearman_ci: las dos listas tienen que medir lo mismo")
    base = spearman(xs, ys)
    if base is None:
        return None
    pairs = list(zip(xs, ys, strict=True))
    rng = random.Random(seed)
    rhos = []
    for _ in range(reps):
        picked = [pairs[rng.randrange(len(pairs))] for _ in range(len(pairs))]
        rho = spearman([a for a, _ in picked], [b for _, b in picked])
        if rho is not None:
            rhos.append(rho)
    if len(rhos) < 2:
        return None
    rhos.sort()
    lo, hi = _quantiles(rhos, ci)
    return base, lo, hi


def replicability(
    first: Sequence[float], second: Sequence[float], max_median_abs_diff: float, min_spearman: float
) -> dict[str, float | bool | None]:
    """¿La cifra de cada circuito se sostiene de un año al otro? (criterio P1-6).

    `first` y `second` son las medianas de los mismos circuitos en los dos años, en el mismo orden.
    Replica si la mediana de las diferencias absolutas no pasa `max_median_abs_diff` **y** la
    correlación de Spearman llega a `min_spearman`. **Los dos umbrales los elegimos nosotros**: no
    salen de ninguna fuente ni de una prueba estadística (ver P1-6).
    """
    if len(first) != len(second):
        raise ValueError("replicability: las dos listas tienen que medir lo mismo")
    diffs = [abs(a - b) for a, b in zip(first, second, strict=True)]
    median_abs_diff = median(diffs) if diffs else None
    rho = spearman(first, second)
    passes = (
        median_abs_diff is not None
        and rho is not None
        and median_abs_diff <= max_median_abs_diff
        and rho >= min_spearman
    )
    return {
        "n_circuits": len(first),
        "median_abs_diff_s": median_abs_diff,
        "spearman": rho,
        "max_median_abs_diff_s": max_median_abs_diff,
        "min_spearman": min_spearman,
        "replicates": passes,
    }


def is_fragile(
    n_first: int, n_second: int, diff_between_years: float | None, min_stops: int = 10
) -> bool:
    """Criterio P1-3b: un solo año, menos de `min_stops` en alguno, o más de 2 s entre años."""
    if n_first == 0 or n_second == 0:
        return True
    if n_first < min_stops or n_second < min_stops:
        return True
    return diff_between_years is not None and abs(diff_between_years) > 2.0
