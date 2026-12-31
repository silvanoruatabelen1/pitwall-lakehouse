"""P2, degradación de neumáticos: cuánto tiempo pierde una vuelta por cada vuelta de neumático.

Un ajuste **por carrera seca de 2024-2025** (criterio P2-1b: la unidad es la carrera), con

    duración de la vuelta ~ efecto fijo de piloto + número de vuelta + compuesto + edad × compuesto

y **errores agrupados por piloto** dentro de esa carrera. Después se resume **por compuesto entre
carreras, remuestreando carreras** (`summarize_by_compound`).

**El coeficiente del número de vuelta se llama «combustible + evolución de la pista».** Junta las
dos cosas y no se pueden separar con estos datos: a medida que avanza la carrera el auto pierde
combustible *y* la pista va gomándose. Nunca se presenta como efecto del combustible (P2-4).

El efecto fijo de piloto se mete como una columna por piloto y **sin intercepto**: así absorbe el
ritmo propio de cada uno y el coeficiente de edad se estima sólo con la variación de adentro de cada
piloto. Por eso también hay que descartar un nivel de compuesto, que si no queda colineal con el
conjunto de pilotos.

Depende de `numpy` y `statsmodels`, que **vienen preinstalados en la versión 4 del entorno
serverless** (medido: `statsmodels 0.14.4`, `numpy 2.1.3`); no se instala nada desde PyPI.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from statistics import median

import numpy as np
import statsmodels.api as sm

SEED = 20260730
REPS = 2000
CI = 0.95

#: Vueltas de hasta este múltiplo de la mediana del piloto en esa carrera (criterio P2-8).
SLOW_LAP_FACTOR = 1.07

#: Mínimos para estimar la pendiente de un compuesto dentro de una carrera. Elegidos antes de mirar
#: ningún resultado: con menos que esto la pendiente la decide un puñado de vueltas.
MIN_LAPS_PER_COMPOUND = 10
MIN_STINTS_PER_COMPOUND = 2
MIN_AGE_RANGE = 3

#: Por debajo de esto, la edad casi no tiene variación propia y su coeficiente no se interpreta
#: (criterio P2-3).
MIN_INDEPENDENT_VARIATION = 0.30


@dataclass(frozen=True)
class Lap:
    """Una vuelta limpia. Lo mínimo que el modelo necesita."""

    driver: int
    lap_number: int
    stint: int
    compound: str
    tyre_age: float
    lap_duration: float


@dataclass
class CompoundFit:
    """La pendiente de un compuesto en una carrera: segundos de más por vuelta de neumático."""

    compound: str
    n_laps: int
    n_stints: int
    estimable: bool
    reason: str | None = None
    slope_s_per_lap: float | None = None
    std_error: float | None = None
    ci_low: float | None = None
    ci_high: float | None = None
    #: Variación independiente de la columna de edad de este compuesto (criterio P2-3b).
    independent_variation: float | None = None

    @property
    def differs_from_zero(self) -> bool:
        """Falso si el intervalo cruza el cero: ahí se informa «no distinguible de cero» (P2-2)."""
        if self.ci_low is None or self.ci_high is None:
            return False
        return self.ci_low > 0.0 or self.ci_high < 0.0


@dataclass
class RaceFit:
    """El ajuste de una carrera entera."""

    n_laps: int
    n_drivers: int
    estimable: bool
    reason: str | None = None
    #: Coeficiente del número de vuelta: **combustible + evolución de la pista**, no separables.
    lap_coef_s: float | None = None
    lap_coef_se: float | None = None
    #: Variación independiente del número de vuelta (criterio P2-3).
    independent_variation: float | None = None
    compounds: dict[str, CompoundFit] = field(default_factory=dict)


def filter_slow_laps(laps: Sequence[Lap], factor: float = SLOW_LAP_FACTOR) -> list[Lap]:
    """Deja las vueltas de hasta `factor` veces la mediana de ese piloto en esa carrera (P2-8).

    El umbral es **por piloto**, no de la carrera: un piloto lento de punta a punta no tiene por qué
    perder todas sus vueltas. Se fijó en 1,07 antes de ver ningún coeficiente.
    """
    por_piloto: dict[int, list[float]] = {}
    for lap in laps:
        por_piloto.setdefault(lap.driver, []).append(lap.lap_duration)
    techo = {d: median(v) * factor for d, v in por_piloto.items()}
    return [lap for lap in laps if lap.lap_duration <= techo[lap.driver]]


def _design(laps: Sequence[Lap]) -> tuple[np.ndarray, list[str], list[str]]:
    """Arma la matriz del modelo. Devuelve (X, nombres de columna, compuestos con pendiente).

    Columnas, en orden: una por piloto (efecto fijo, sin intercepto), el número de vuelta, una por
    compuesto salvo el de referencia, y una de edad por cada compuesto presente.
    """
    drivers = sorted({lap.driver for lap in laps})
    compounds = sorted({lap.compound for lap in laps})
    base = compounds[0]  # el de referencia: su nivel queda dentro de los efectos fijos

    cols: list[np.ndarray] = []
    names: list[str] = []
    for d in drivers:
        cols.append(np.array([1.0 if lap.driver == d else 0.0 for lap in laps]))
        names.append(f"piloto_{d}")
    cols.append(np.array([float(lap.lap_number) for lap in laps]))
    names.append("vuelta")
    for c in compounds:
        if c == base:
            continue
        cols.append(np.array([1.0 if lap.compound == c else 0.0 for lap in laps]))
        names.append(f"compuesto_{c}")
    for c in compounds:
        cols.append(np.array([lap.tyre_age if lap.compound == c else 0.0 for lap in laps]))
        names.append(f"edad_{c}")
    return np.column_stack(cols), names, compounds


def tolerances(laps: Sequence[Lap]) -> dict[str, float | None]:
    """Variación independiente de cada columna del modelo (criterio P2-3b).

    Para cada regresor de interés —el número de vuelta y la edad de cada compuesto— se explica esa
    columna con **todas las demás columnas del modelo** y se devuelve 1 − R². Es la «tolerancia» de
    toda la vida (el inverso del factor de inflación de la varianza).

    Descontar *todo lo demás*, el compuesto incluido, es lo que pide P2-3b. La cifra de la sección 2
    del paso 0 (69,6 %) descuenta sólo piloto × carrera, y por eso es mucho más optimista.

    **Una tolerancia baja no significa que el coeficiente esté mal**: significa que está medido con
    poca precisión, y eso tiene que verse en su intervalo, no esconderse.
    """
    if len(laps) < 3:
        return {}
    x, names, _ = _design(laps)
    out: dict[str, float | None] = {}
    for i, name in enumerate(names):
        if name != "vuelta" and not name.startswith("edad_"):
            continue
        y = x[:, i]
        total = float(np.sum((y - y.mean()) ** 2))
        if total == 0:
            out[name] = None
            continue
        otras = np.delete(x, i, axis=1)
        resid = y - otras @ np.linalg.lstsq(otras, y, rcond=None)[0]
        out[name] = float(np.sum(resid**2) / total)
    return out


def independent_variation(laps: Sequence[Lap]) -> float | None:
    """Variación independiente del **número de vuelta** (criterio P2-3).

    Es la tolerancia de esa columna: si baja de `MIN_INDEPENDENT_VARIATION` la celda se marca
    colineal y **el coeficiente de vuelta no se interpreta**. Atajo de `tolerances`.
    """
    return tolerances(laps).get("vuelta")


def _compound_counts(laps: Sequence[Lap]) -> dict[str, tuple[int, int, float]]:
    """Por compuesto: vueltas, stints distintos y rango de edad."""
    out: dict[str, tuple[int, int, float]] = {}
    for c in sorted({lap.compound for lap in laps}):
        suyas = [lap for lap in laps if lap.compound == c]
        edades = [lap.tyre_age for lap in suyas]
        stints = {(lap.driver, lap.stint) for lap in suyas}
        out[c] = (len(suyas), len(stints), max(edades) - min(edades))
    return out


def fit_race(
    laps: Sequence[Lap],
    min_laps: int = 60,
    min_stints: int = 5,
    min_drivers_with_2_stints: int = 3,
) -> RaceFit:
    """Ajusta una carrera, con errores agrupados por piloto (criterio P2-1b).

    Los tres mínimos son los de P2-1: **60 vueltas limpias**, **5 stints** y **3 pilotos con 2 o más
    stints** (los dos primeros son `degradation_min_laps` y `degradation_min_stints` de
    `model_params`). El tercero es el que importa de verdad: sin pilotos que hayan rodado con dos
    compuestos distintos, la edad no se puede separar del número de vuelta.

    Un compuesto que no llega a sus propios mínimos se marca **no estimable** y no se fuerza: su
    columna se saca del modelo, porque dejarla ensucia los errores de las demás.
    """
    laps = list(laps)
    drivers = sorted({lap.driver for lap in laps})
    base = RaceFit(n_laps=len(laps), n_drivers=len(drivers), estimable=False)
    if len(laps) < min_laps:
        base.reason = f"menos de {min_laps} vueltas limpias"
        return base
    stints = {(lap.driver, lap.stint) for lap in laps}
    if len(stints) < min_stints:
        base.reason = f"menos de {min_stints} stints"
        return base
    por_piloto: dict[int, set[int]] = {}
    for d, st in stints:
        por_piloto.setdefault(d, set()).add(st)
    con_dos = sum(1 for v in por_piloto.values() if len(v) >= 2)
    if con_dos < min_drivers_with_2_stints:
        base.reason = f"menos de {min_drivers_with_2_stints} pilotos con 2 o más stints"
        return base

    counts = _compound_counts(laps)
    fits: dict[str, CompoundFit] = {}
    usables: list[str] = []
    for c, (n, stints, rango) in counts.items():
        motivo = None
        if n < MIN_LAPS_PER_COMPOUND:
            motivo = f"menos de {MIN_LAPS_PER_COMPOUND} vueltas"
        elif stints < MIN_STINTS_PER_COMPOUND:
            motivo = f"menos de {MIN_STINTS_PER_COMPOUND} stints"
        elif rango < MIN_AGE_RANGE:
            motivo = f"la edad varía menos de {MIN_AGE_RANGE} vueltas"
        fits[c] = CompoundFit(c, n, stints, estimable=motivo is None, reason=motivo)
        if motivo is None:
            usables.append(c)

    # Sólo entran al modelo las vueltas de los compuestos estimables: una columna de edad que no se
    # puede identificar deteriora los errores de las que sí.
    usadas = [lap for lap in laps if lap.compound in usables]
    base.compounds = fits
    if not usables or len(usadas) < min_laps:
        base.reason = "ningún compuesto llega a los mínimos"
        return base

    x, names, _ = _design(usadas)
    y = np.array([lap.lap_duration for lap in usadas], dtype=float)
    if np.linalg.matrix_rank(x) < x.shape[1]:
        base.reason = "la matriz del modelo es deficiente de rango"
        return base
    grupos = np.array([lap.driver for lap in usadas])
    modelo = sm.OLS(y, x).fit(cov_type="cluster", cov_kwds={"groups": grupos})

    idx = {n: i for i, n in enumerate(names)}
    low, high = modelo.conf_int(alpha=1 - CI).T
    tol = tolerances(usadas)
    out = RaceFit(
        n_laps=len(usadas),
        n_drivers=len(drivers),
        estimable=True,
        lap_coef_s=float(modelo.params[idx["vuelta"]]),
        lap_coef_se=float(modelo.bse[idx["vuelta"]]),
        independent_variation=tol.get("vuelta"),
        compounds=fits,
    )
    for c in usables:
        i = idx[f"edad_{c}"]
        f = fits[c]
        f.slope_s_per_lap = float(modelo.params[i])
        f.std_error = float(modelo.bse[i])
        f.ci_low, f.ci_high = float(low[i]), float(high[i])
        f.independent_variation = tol.get(f"edad_{c}")
    return out


@dataclass
class CommonFit:
    """Variante posterior al resultado de P2: **una pendiente de edad** común a los compuestos.

    Cada compuesto conserva su nivel (constante), pero comparten la pendiente. Es lo que usa P5
    (criterio P5-R1): P2 mostró que las tres pendientes por compuesto se pisan, así que separar la
    tasa por compuesto agrega ruido y no información.
    """

    n_laps: int
    n_drivers: int
    estimable: bool
    reason: str | None = None
    slope_s_per_lap: float | None = None
    std_error: float | None = None
    lap_coef_s: float | None = None
    independent_variation: float | None = None


def _design_common(laps: Sequence[Lap]) -> tuple[np.ndarray, list[str]]:
    """Piloto (sin intercepto), vuelta, nivel de cada compuesto menos uno y **una** edad."""
    drivers = sorted({lap.driver for lap in laps})
    compounds = sorted({lap.compound for lap in laps})
    cols: list[np.ndarray] = []
    names: list[str] = []
    for d in drivers:
        cols.append(np.array([1.0 if lap.driver == d else 0.0 for lap in laps]))
        names.append(f"piloto_{d}")
    cols.append(np.array([float(lap.lap_number) for lap in laps]))
    names.append("vuelta")
    for c in compounds[1:]:
        cols.append(np.array([1.0 if lap.compound == c else 0.0 for lap in laps]))
        names.append(f"compuesto_{c}")
    cols.append(np.array([lap.tyre_age for lap in laps], dtype=float))
    names.append("edad")
    return np.column_stack(cols), names


def fit_race_common(
    laps: Sequence[Lap],
    min_laps: int = 60,
    min_stints: int = 5,
    min_drivers_with_2_stints: int = 3,
) -> CommonFit:
    """Ajusta una carrera con una pendiente de edad común (criterio P5-R1).

    Mismos mínimos de carrera que `fit_race`; un compuesto que no llega a `MIN_LAPS_PER_COMPOUND`
    vueltas o `MIN_STINTS_PER_COMPOUND` stints sale del modelo (su nivel no se puede estimar).
    Errores agrupados por piloto, como en P2.
    """
    laps = list(laps)
    drivers = sorted({lap.driver for lap in laps})
    base = CommonFit(n_laps=len(laps), n_drivers=len(drivers), estimable=False)
    if len(laps) < min_laps:
        base.reason = f"menos de {min_laps} vueltas limpias"
        return base
    stints = {(lap.driver, lap.stint) for lap in laps}
    if len(stints) < min_stints:
        base.reason = f"menos de {min_stints} stints"
        return base
    por_piloto: dict[int, set[int]] = {}
    for d, st in stints:
        por_piloto.setdefault(d, set()).add(st)
    if sum(1 for v in por_piloto.values() if len(v) >= 2) < min_drivers_with_2_stints:
        base.reason = f"menos de {min_drivers_with_2_stints} pilotos con 2 o más stints"
        return base

    usables = {
        c
        for c, (n, st, _) in _compound_counts(laps).items()
        if n >= MIN_LAPS_PER_COMPOUND and st >= MIN_STINTS_PER_COMPOUND
    }
    usadas = [lap for lap in laps if lap.compound in usables]
    if len(usadas) < min_laps:
        base.reason = "ningún compuesto llega a los mínimos"
        return base
    edades = [lap.tyre_age for lap in usadas]
    if max(edades) - min(edades) < MIN_AGE_RANGE:
        base.reason = f"la edad varía menos de {MIN_AGE_RANGE} vueltas"
        return base

    x, names = _design_common(usadas)
    y = np.array([lap.lap_duration for lap in usadas], dtype=float)
    if np.linalg.matrix_rank(x) < x.shape[1]:
        base.reason = "la matriz del modelo es deficiente de rango"
        return base
    grupos = np.array([lap.driver for lap in usadas])
    modelo = sm.OLS(y, x).fit(cov_type="cluster", cov_kwds={"groups": grupos})
    idx = {n: i for i, n in enumerate(names)}
    i = idx["edad"]
    col = x[:, i]
    total = float(np.sum((col - col.mean()) ** 2))
    otras = np.delete(x, i, axis=1)
    resid = col - otras @ np.linalg.lstsq(otras, col, rcond=None)[0]
    return CommonFit(
        n_laps=len(usadas),
        n_drivers=len(drivers),
        estimable=True,
        slope_s_per_lap=float(modelo.params[i]),
        std_error=float(modelo.bse[i]),
        lap_coef_s=float(modelo.params[idx["vuelta"]]),
        independent_variation=float(np.sum(resid**2) / total) if total > 0 else None,
    )


def summarize_by_compound(
    fits: Sequence[RaceFit], reps: int = REPS, seed: int = SEED, ci: float = CI
) -> dict[str, dict[str, float | int | None]]:
    """Resume por compuesto **entre carreras, remuestreando carreras** (criterio P2-1b).

    Cada carrera aporta **una** pendiente por compuesto, no sus vueltas: la carrera es la unidad que
    se repite. La cifra que se publica es la mediana de esas pendientes y su intervalo sale de
    sortear carreras con reposición, igual que la cifra global de P1.
    """
    estimables = [f for f in fits if f.estimable]
    compuestos = sorted({c for f in estimables for c, cf in f.compounds.items() if cf.estimable})
    out: dict[str, dict[str, float | int | None]] = {}
    for c in compuestos:
        valores = [
            f.compounds[c].slope_s_per_lap
            for f in estimables
            if c in f.compounds and f.compounds[c].estimable
        ]
        valores = [v for v in valores if v is not None]
        fila: dict[str, float | int | None] = {
            "n_carreras": len(valores),
            "mediana_s_por_vuelta": median(valores) if valores else None,
            "ci_low": None,
            "ci_high": None,
            "carreras_con_pendiente_positiva": sum(1 for v in valores if v > 0),
        }
        if len(valores) >= 2:
            rng = random.Random(seed)
            medianas = sorted(median(rng.choices(valores, k=len(valores))) for _ in range(reps))
            last = len(medianas) - 1
            fila["ci_low"] = medianas[max(0, min(last, round((1 - ci) / 2 * last)))]
            fila["ci_high"] = medianas[max(0, min(last, round((1 - (1 - ci) / 2) * last)))]
        out[c] = fila
    return out


def lap_coefficient_summary(fits: Sequence[RaceFit]) -> dict[str, int | float | None]:
    """El coeficiente de vuelta entre carreras: **combustible + evolución de la pista** (P2-10).

    Se informa en cuántas carreras sale negativo, que es lo esperado: con menos combustible y la
    pista más gomada, una vuelta más tarde debería ser más rápida.
    """
    valores = [f.lap_coef_s for f in fits if f.estimable and f.lap_coef_s is not None]
    return {
        "n_carreras": len(valores),
        "negativas": sum(1 for v in valores if v < 0),
        "positivas": sum(1 for v in valores if v > 0),
        "mediana_s_por_vuelta": median(valores) if valores else None,
    }


def compound_order_holds(summary: dict[str, dict[str, float | int | None]]) -> bool | None:
    """¿Se cumple SOFT > MEDIUM > HARD en la pendiente? (criterio P2-5).

    None si falta alguno de los tres. El **orden** es lo que se defiende; el valor absoluto, no.
    """
    try:
        soft = summary["SOFT"]["mediana_s_por_vuelta"]
        medium = summary["MEDIUM"]["mediana_s_por_vuelta"]
        hard = summary["HARD"]["mediana_s_por_vuelta"]
    except KeyError:
        return None
    if soft is None or medium is None or hard is None:
        return None
    return soft > medium > hard
