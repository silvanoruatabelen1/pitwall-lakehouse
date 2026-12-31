"""P5, cuándo conviene una parada extra: la regla, la tasa de desgaste y la propagación del error.

**La regla.** Con la tasa de desgaste `r` (s por vuelta de edad de la goma), la edad actual `a`, las
vueltas que faltan `N` y la pérdida de parar `L`, una parada **extra** conviene si

    r · a · N  >  L

**Por qué el coeficiente de vuelta se cancela.** Seguir en pista cuesta, vuelta a vuelta,
`base + c·(v+k) + r·(a+k)`, con `v` la vuelta actual, `k = 1..N` y `c` el coeficiente de vuelta
(combustible + evolución de la pista). Parar cuesta `L` más `base + c·(v+k) + r·k`: la goma nueva
arranca en edad 0. Al restar, `c·(v+k)` es **igual en las dos** —depende de en qué vuelta de la
carrera se corre, no de qué goma se lleva— y desaparece; lo mismo pasa con `base` y con el nivel del
compuesto (misma goma). Queda `r·Σ(a+k) − r·Σk = r·a·N`. `diferencia_de_tiempos` lo calcula vuelta
por vuelta y los tests comprueban que da `r·a·N` para cualquier `c`.

**Supuestos** (criterio P5-2): desgaste lineal en la edad, goma nueva del mismo compuesto, sin
tráfico ni posición en pista, `L` constante, y la parada extra como única diferencia.

**Sólo biblioteca estándar**, como `p1.py` y `p4.py`: corre en el CI sin instalar nada. La
estimación de la pendiente, que necesita statsmodels, vive en `p2.fit_race_common`.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from datetime import datetime
from statistics import mean, median, stdev
from typing import Any

from pitwall.p1 import CI, REPS, SEED, spearman, spearman_ci

#: Criterio P5-R3: los dos umbrales son nuestros, no salen de ninguna fuente.
MAX_MEDIAN_ABS_DIFF_S = 0.02
MIN_SPEARMAN = 0.6
#: Con menos circuitos el veredicto es «no se puede decir» y se trata como que no replica.
MIN_CIRCUITS = 8
#: Sorteos de la propagación (criterio P5-4).
DRAWS = 4000

CONVIENE = "conviene"
NO_CONVIENE = "no conviene"
INDECISO = "no se puede decidir"
FUERA = "fuera de rango"


def _quantile(ordered: Sequence[float], q: float) -> float:
    last = len(ordered) - 1
    return ordered[max(0, min(last, round(q * last)))]


def _interval(values: Sequence[float], ci: float = CI) -> tuple[float, float]:
    ordered = sorted(values)
    return _quantile(ordered, (1 - ci) / 2), _quantile(ordered, 1 - (1 - ci) / 2)


# --------------------------------------------------------------------------------------- la regla
def extra_stop_pays(rate: float, age: float, laps_left: float, loss: float) -> bool:
    """`r · a · N > L`: ¿la goma gastada cuesta más que parar? (criterio P5-1)."""
    return rate * age * laps_left > loss


def break_even_laps(rate: float, age: float, loss: float) -> float | None:
    """Vueltas de equilibrio `N* = L / (r · a)`; None si `r · a` no es positivo."""
    if rate * age <= 0:
        return None
    return loss / (rate * age)


def time_difference(
    rate: float, age: float, laps_left: int, loss: float, lap_coef: float, lap_now: int = 20
) -> float:
    """Tiempo de seguir menos tiempo de parar, **vuelta por vuelta**, con un coeficiente de vuelta.

    Positivo = conviene parar. Está para demostrar que `lap_coef` no cambia el resultado: es la
    comprobación numérica de la cuenta de la cabecera (criterio P5-1).
    """
    seguir = sum(
        90.0 + lap_coef * (lap_now + k) + rate * (age + k) for k in range(1, laps_left + 1)
    )
    parar = loss + sum(90.0 + lap_coef * (lap_now + k) + rate * k for k in range(1, laps_left + 1))
    return seguir - parar


# ------------------------------------------------------------------------- la tasa de desgaste
def heterogeneity(
    slopes: Sequence[float],
    ses: Sequence[float],
    reps: int = REPS,
    seed: int = SEED,
    ci: float = CI,
) -> dict[str, float | int | None]:
    """¿Cuánto de la dispersión entre carreras queda al descontar el error de estimación? (P5-R2).

    `τ² = máx(0, var(b) − media(se²))`: de lo que se mueven las pendientes de una carrera a otra,
    una parte es error de medición (cada una viene con su `se`) y el resto es diferencia real.
    `real_fraction = τ² / var(b)` es esa parte real. **No dice por qué** hay diferencia (circuito,
    año, clima, estrategia): hay una carrera por circuito y año.
    """
    if len(slopes) != len(ses):
        raise ValueError("heterogeneity: las dos listas tienen que medir lo mismo")
    if len(slopes) < 3:
        return {"n": len(slopes), "real_fraction": None}

    def one(b: Sequence[float], s: Sequence[float]) -> tuple[float, float, float, float | None]:
        var_b = stdev(b) ** 2
        err = mean(x * x for x in s)
        tau2 = max(0.0, var_b - err)
        return var_b, err, tau2, (tau2 / var_b if var_b > 0 else None)

    var_b, err, tau2, frac = one(slopes, ses)
    rng = random.Random(seed)
    pairs = list(zip(slopes, ses, strict=True))
    fracs = []
    for _ in range(reps):
        pick = [pairs[rng.randrange(len(pairs))] for _ in pairs]
        f = one([p[0] for p in pick], [p[1] for p in pick])[3]
        if f is not None:
            fracs.append(f)
    lo, hi = _interval(fracs, ci) if fracs else (None, None)
    return {
        "n": len(slopes),
        "var_between": var_b,
        "mean_se2": err,
        "tau2": tau2,
        "tau": tau2**0.5,
        "sd_between": var_b**0.5,
        "real_fraction": frac,
        "ci_low": lo,
        "ci_high": hi,
    }


def replication(
    y2024: Sequence[float],
    y2025: Sequence[float],
    se2024: Sequence[float],
    se2025: Sequence[float],
    reps: int = REPS,
    seed: int = SEED,
    ci: float = CI,
) -> dict[str, float | int | bool | None]:
    """Replicabilidad 2024 contra 2025 de la pendiente por circuito (criterio P5-R3).

    Los mismos circuitos en las dos listas, en el mismo orden. Los intervalos remuestrean
    **circuitos**, que es la unidad de esta comparación. `noise` es la mediana de
    `√(se₂₀₂₄² + se₂₀₂₅²)`: cuánto diferirían dos años **sólo por error de medición**.
    """
    n = len(y2024)
    diffs = [abs(a - b) for a, b in zip(y2024, y2025, strict=True)]
    out: dict[str, float | int | bool | None] = {
        "n_circuits": n,
        "median_abs_diff": median(diffs) if diffs else None,
        "spearman": spearman(y2024, y2025) if n >= 3 else None,
        "noise": median((a * a + b * b) ** 0.5 for a, b in zip(se2024, se2025, strict=True))
        if n
        else None,
        "mad_ci_low": None,
        "mad_ci_high": None,
        "spearman_ci_low": None,
        "spearman_ci_high": None,
    }
    if n >= 2:
        rng = random.Random(seed)
        mads = []
        for _ in range(reps):
            idx = [rng.randrange(n) for _ in range(n)]
            mads.append(median(diffs[i] for i in idx))
        out["mad_ci_low"], out["mad_ci_high"] = _interval(mads, ci)
        sp = spearman_ci(y2024, y2025, reps=reps, seed=seed, ci=ci)
        if sp is not None:
            out["spearman_ci_low"], out["spearman_ci_high"] = sp[1], sp[2]
    rho = out["spearman"]
    mad = out["median_abs_diff"]
    out["enough_circuits"] = n >= MIN_CIRCUITS
    out["replicates"] = bool(
        n >= MIN_CIRCUITS
        and mad is not None
        and rho is not None
        and mad <= MAX_MEDIAN_ABS_DIFF_S
        and rho >= MIN_SPEARMAN
    )
    return out


def general_rate(slopes: Sequence[float]) -> tuple[float, float]:
    """Tasa general: media de las pendientes y **desviación entre carreras** (criterio P5-R4).

    La incertidumbre es lo que se movería la pendiente de una carrera cualquiera, no el error de la
    media: es lo que importa cuando se aplica a una carrera que no está en la muestra.
    """
    return mean(slopes), stdev(slopes)


def circuit_rate(slopes: Sequence[float], ses: Sequence[float]) -> tuple[float, float]:
    """Tasa de un circuito: media de sus carreras secas y `√(Σse²)/n` (criterio P5-R4).

    **No incluye la variación entre años**, así que con replicabilidad moderada se queda corta.
    """
    n = len(slopes)
    return mean(slopes), (sum(s * s for s in ses) ** 0.5) / n


# --------------------------------------------------------------------------- la propagación
def normal_draws(mu: float, sd: float, n: int = DRAWS, seed: int = SEED) -> list[float]:
    """Sorteos normales **sin truncar**: una tasa negativa tiene que empujar a «no conviene»."""
    rng = random.Random(seed)
    return [rng.gauss(mu, sd) for _ in range(n)]


def resampled_median_draws(
    values: Sequence[float], n: int = DRAWS, seed: int = SEED
) -> list[float]:
    """Medianas de remuestreos de `values`: la incertidumbre de la pérdida en verde de P1."""
    data = list(values)
    rng = random.Random(seed)
    return [median(rng.choices(data, k=len(data))) for _ in range(n)]


def cluster_median_draws(
    clusters: Sequence[Sequence[float]], n: int = DRAWS, seed: int = SEED
) -> list[float]:
    """Igual, sorteando **carreras** enteras (la cifra global de P1, criterio P1-1c)."""
    groups = [list(c) for c in clusters if c]
    rng = random.Random(seed)
    return [median(v for g in rng.choices(groups, k=len(groups)) for v in g) for _ in range(n)]


def verdict(differences: Sequence[float], ci: float = CI) -> str:
    """Criterio P5-4: «conviene» si el intervalo del 95 % de `r·a·N − L` queda sobre cero,
    «no conviene» si queda bajo cero, «no se puede decidir» si lo cruza."""
    lo, hi = _interval(differences, ci)
    if lo > 0:
        return CONVIENE
    if hi < 0:
        return NO_CONVIENE
    return INDECISO


class Scenario:
    """Los sorteos de `r` y `L` de un régimen: con ellos se decide cualquier `(a, N)`.

    `loss` son los sorteos de la pérdida **de ese régimen**: la de P1 en verde, o la de P1 menos el
    ahorro de P4 bajo neutralización.
    """

    def __init__(self, rate: Sequence[float], loss: Sequence[float], max_age: float) -> None:
        if len(rate) != len(loss):
            raise ValueError("Scenario: los sorteos de tasa y de pérdida tienen que medir lo mismo")
        self.rate = list(rate)
        self.loss = list(loss)
        self.max_age = max_age

    def differences(self, age: float, laps_left: int) -> list[float]:
        return [r * age * laps_left - ell for r, ell in zip(self.rate, self.loss, strict=True)]

    def decide(self, age: float, laps_left: int) -> str:
        """Criterio P5-5: nunca se evalúa más allá de las edades observadas (`max_age`)."""
        if age + laps_left > self.max_age:
            return FUERA
        return verdict(self.differences(age, laps_left))

    def break_even(self, age: float) -> dict[str, float | None]:
        """`N* = L/(r·a)` con intervalo del 95 %, sobre los sorteos con `r > 0`."""
        stars = [ell / (r * age) for r, ell in zip(self.rate, self.loss, strict=True) if r > 0]
        share_positive = len(stars) / len(self.rate)
        if len(stars) < 2:
            return {
                "median": None,
                "low": None,
                "high": None,
                "share_rate_positive": share_positive,
            }
        lo, hi = _interval(stars)
        return {
            "median": median(stars),
            "low": lo,
            "high": hi,
            "share_rate_positive": share_positive,
        }

    def thresholds(self, age: float, max_laps: int = 60) -> dict[str, int | None]:
        """Menor `N` que da «conviene» y mayor `N` que da «no conviene», dentro del rango."""
        conviene = no_conviene = None
        for n in range(1, max_laps + 1):
            v = self.decide(age, n)
            if v == CONVIENE and conviene is None:
                conviene = n
            if v == NO_CONVIENE:
                no_conviene = n
        return {"conviene_desde": conviene, "no_conviene_hasta": no_conviene}

    def grid(
        self, ages: Sequence[int] = (10, 20, 30), max_laps: int = 60
    ) -> dict[str, dict[int, dict[str, int]] | dict[str, float | int | None]]:
        """Cuenta los veredictos de la grilla `a × N` (criterio P5-6), por edad y en total."""
        por_edad: dict[int, dict[str, int]] = {}
        total = {CONVIENE: 0, NO_CONVIENE: 0, INDECISO: 0, FUERA: 0}
        for a in ages:
            fila = {CONVIENE: 0, NO_CONVIENE: 0, INDECISO: 0, FUERA: 0}
            for n in range(1, max_laps + 1):
                v = self.decide(a, n)
                fila[v] += 1
                total[v] += 1
            por_edad[a] = fila
        evaluados = total[CONVIENE] + total[NO_CONVIENE] + total[INDECISO]
        return {
            "por_edad": por_edad,
            "total": total,
            "resumen": {
                "en_rango": evaluados,
                "pct_indeciso": (100 * total[INDECISO] / evaluados) if evaluados else None,
            },
        }


def age_limit(ages: Sequence[float], q: float = 0.95) -> float:
    """Percentil 95 de las edades de goma observadas (criterio P5-5)."""
    return _quantile(sorted(ages), q)


# ------------------------------------------------------------------------------- el contraste
def two_compounds_used(compounds: Sequence[str | None]) -> bool:
    """¿Ya cumplió con dos especificaciones de seco distintas? (art. 30.5 de la FIA, criterio P5-3).

    Cuenta la goma que lleva puesta. Un compuesto desconocido o de lluvia no suma; si usó lluvia el
    piloto queda exento, pero esas carreras ya están afuera por mojadas.
    """
    return len({c for c in compounds if c in ("SOFT", "MEDIUM", "HARD")}) >= 2


def state_at(
    when: datetime,
    laps: Sequence[tuple[int, datetime | None, float | None]],
    stints: Sequence[tuple[int, str | None, int, int, int]],
) -> dict[str, Any] | None:
    """Situación de un piloto en el instante `when` (criterio P5-7).

    `laps`: `(número de vuelta, inicio, duración)`; `stints`: `(número, compuesto, vuelta inicial,
    vuelta final, edad al arrancar)`. Devuelve la vuelta en curso, la edad de la goma y los
    compuestos usados hasta ahí, o None si el piloto no estaba corriendo: sin vuelta en curso, con
    la vuelta sin duración (un abandono) o sin stint que la cubra. Las vueltas sin hora de inicio
    no se pueden ubicar y se ignoran.
    """
    previas = [t for t in laps if t[1] is not None and t[1] <= when]
    if not previas:
        return None
    lap_no, _, dur = max(previas, key=lambda t: t[1])  # type: ignore[arg-type,return-value]
    if dur is None:
        return None
    actual = [s for s in stints if s[2] <= lap_no <= s[3]]
    if not actual:
        return None
    st = actual[0]
    return {
        "lap": lap_no,
        "age": st[4] + (lap_no - st[2]),
        "compound": st[1],
        "used": [s[1] for s in stints if s[2] <= lap_no],
    }


def contrast_table(
    cases: Sequence[tuple[str, str, bool]],
) -> dict[str, dict[str, int]]:
    """Cruza el veredicto de la regla con lo que hizo el piloto: `(régimen, veredicto, paró)`.

    **Descriptivo.** Que coincidan no prueba que la regla sea correcta, ni lo contrario: ignora
    tráfico, posición y lo que sabía el equipo (criterio P5-7).
    """
    out: dict[str, dict[str, int]] = {}
    for regimen, veredicto, paro in cases:
        fila = out.setdefault(
            regimen,
            {
                f"{v}|{a}": 0
                for v in (CONVIENE, NO_CONVIENE, INDECISO, FUERA)
                for a in ("paró", "siguió")
            },
        )
        fila[f"{veredicto}|{'paró' if paro else 'siguió'}"] += 1
    return out
