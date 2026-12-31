"""P4, ahorro al parar bajo neutralización (auto de seguridad o virtual).

**Pérdida bajo neutralización** (criterio P4-A): la suma de las dos vueltas de la parada (entrada y
salida) del que paró **menos la mediana de esas mismas dos vueltas** de los pilotos de la misma
carrera que **no pararon en esas dos vueltas**, con **3 referencias o más**. No usa el ritmo verde
propio del piloto, porque bajo neutralización todos van lento y esa referencia inflaría la pérdida.

**Ahorro** (criterio P4-B): pérdida en verde de P1 del mismo circuito **menos** esa pérdida.

**Resumen** (criterio P4-C): primero por carrera, después entre carreras remuestreando **carreras**,
y en cada remuestreo también se vuelve a sortear la cifra de P1. Auto de seguridad y virtual van
siempre separados.

Declarado de antemano (criterio P4-F): quedan fuera los períodos donde paró casi toda la parrilla
(no hay 3 referencias); quienes no pararon **no son un grupo elegido al azar**; el número de vuelta
no es exactamente el mismo instante para pilotos distintos; y la pérdida en verde se mide contra el
ritmo propio mientras que la neutralizada se mide contra otros pilotos.

Funciones puras sobre filas ya leídas (diccionarios): sin red, sin Spark, sólo biblioteca estándar.
"""

from __future__ import annotations

import random
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from statistics import mean, median
from typing import Any

from pitwall.p1 import CI, REPS, SEED

SAFETY_CAR = "SAFETY_CAR"
VIRTUAL = "VIRTUAL_SAFETY_CAR"
REGIMES = (SAFETY_CAR, VIRTUAL)

#: Criterio P4-A: referencias mínimas por parada.
MIN_REFS = 3
#: Criterio P4-B: paradas de P1 que tiene que tener el circuito para que su cifra valga.
MIN_P1_STOPS = 10
#: Criterio P4-D (P4-3): paradas, períodos y carreras para publicar un régimen.
MIN_STOPS = 30
MIN_PERIODS = 5
MIN_RACES = 3
#: Singapore y Zandvoort cambiaron el límite de velocidad del carril en 2025: van por año.
PER_YEAR = frozenset({"Singapore", "Zandvoort"})

Row = Mapping[str, Any]
Laps = Mapping[tuple[int, int, int], tuple[float | None, bool]]


def p1_key(circuit: str, season: int, pooled_seasons: bool = True) -> tuple[str, int | None]:
    """A qué cifra de P1 se compara una carrera.

    Por defecto, la **mediana agrupada de 2024-2025** del circuito (la definición de Imola), salvo
    Singapore y Zandvoort, que van por año. Con `pooled_seasons=False` (2026, aparte) siempre por
    año: es otro reglamento y no se mezcla.
    """
    if not pooled_seasons or circuit in PER_YEAR:
        return circuit, season
    return circuit, None


def p1_samples(main_stops: Sequence[Row], pooled_seasons: bool = True) -> dict[Any, list[float]]:
    """Pérdidas en verde de la muestra principal de P1, agrupadas por la clave de `p1_key`."""
    out: dict[Any, list[float]] = defaultdict(list)
    for s in main_stops:
        out[p1_key(s["circuit_short_name"], int(s["season"]), pooled_seasons)].append(
            float(s["pit_loss_s"])
        )
    return dict(out)


def is_usable(stop: Row) -> bool:
    """Parada válida, de carrera seca, sin bandera roja y con régimen **por instante de entrada**
    de auto de seguridad o de virtual (criterios P4-2b y P4-6)."""
    return bool(
        stop["is_valid"]
        and not stop["race_is_wet"]
        and not stop["under_red"]
        and stop["neutralization_window"] != "RED_FLAG"
        and stop["neutralization_at_entry"] in REGIMES
    )


def _stoppers(all_stops: Sequence[Row]) -> dict[tuple[int, int], set[int]]:
    """Quién paró en cada (sesión, vuelta), con **todas** las filas de paradas, válidas o no."""
    out: dict[tuple[int, int], set[int]] = defaultdict(set)
    for s in all_stops:
        out[(int(s["session_key"]), int(s["lap_number"]))].add(int(s["driver_number"]))
    return out


def references(
    session: int,
    lap: int,
    driver: int,
    laps: Laps,
    drivers: Sequence[int],
    stoppers: Mapping[tuple[int, int], set[int]],
) -> list[float]:
    """Suma de las vueltas `lap` y `lap+1` de cada piloto que sirve de referencia.

    Sirve el que **no paró ni en `lap` ni en `lap+1`**, tiene la duración de las dos y **ninguna es
    vuelta de salida de boxes** (la de salida arrastra el efecto de otra parada).
    """
    pararon = stoppers.get((session, lap), set()) | stoppers.get((session, lap + 1), set())
    out: list[float] = []
    for d in drivers:
        if d == driver or d in pararon:
            continue
        a = laps.get((session, d, lap))
        b = laps.get((session, d, lap + 1))
        if a is None or b is None or a[0] is None or b[0] is None or a[1] or b[1]:
            continue
        out.append(a[0] + b[0])
    return out


def stop_losses(
    all_stops: Sequence[Row], laps: Laps, min_refs: int = MIN_REFS
) -> tuple[list[dict[str, Any]], Counter[str]]:
    """Pérdida bajo neutralización de cada parada usable con `min_refs` referencias o más.

    Devuelve las paradas con su pérdida y un contador de por qué se descartaron las otras, para que
    el informe diga cuántas y por qué (criterio P4-F).
    """
    stoppers = _stoppers(all_stops)
    drivers_by_session: dict[int, set[int]] = defaultdict(set)
    for (session, d, _), _v in laps.items():
        drivers_by_session[session].add(d)
    descartes: Counter[str] = Counter()
    out: list[dict[str, Any]] = []
    for s in all_stops:
        if not is_usable(s):
            continue
        propia = (s["in_lap_duration"], s["out_lap_duration"])
        if propia[0] is None or propia[1] is None:
            descartes["sin_duracion_propia"] += 1
            continue
        session, lap, driver = int(s["session_key"]), int(s["lap_number"]), int(s["driver_number"])
        refs = references(session, lap, driver, laps, sorted(drivers_by_session[session]), stoppers)
        if len(refs) < min_refs:
            descartes[f"menos_de_{min_refs}_referencias"] += 1
            continue
        out.append(
            {
                "session_key": session,
                "driver_number": driver,
                "lap_number": lap,
                "season": int(s["season"]),
                "circuit": s["circuit_short_name"],
                "regime": s["neutralization_at_entry"],
                "period": (session, s["period_start"]),
                "n_refs": len(refs),
                "loss": float(propia[0]) + float(propia[1]) - median(refs),
            }
        )
    return out, descartes


def by_race(losses: Sequence[Row], pooled_seasons: bool = True) -> list[dict[str, Any]]:
    """Primer paso del resumen (criterio P4-C): una fila por carrera y régimen."""
    grupos: dict[tuple[int, str], list[Row]] = defaultdict(list)
    for r in losses:
        grupos[(r["session_key"], r["regime"])].append(r)
    out = []
    for (session, regime), filas in sorted(grupos.items()):
        first = filas[0]
        out.append(
            {
                "session_key": session,
                "regime": regime,
                "circuit": first["circuit"],
                "season": first["season"],
                "key": p1_key(first["circuit"], first["season"], pooled_seasons),
                "n_stops": len(filas),
                "loss_median": median(f["loss"] for f in filas),
                "periods": {f["period"] for f in filas},
            }
        )
    return out


def with_p1(
    races: Sequence[Row], p1: Mapping[Any, Sequence[float]], min_p1: int = MIN_P1_STOPS
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Separa las carreras con cifra de P1 utilizable (≥ `min_p1` paradas) de las que no.

    **Sin plan B con la mediana global** (criterio P4-B): sin cifra de P1, la carrera sale.
    """
    ok, sin = [], []
    for r in races:
        (ok if len(p1.get(r["key"], ())) >= min_p1 else sin).append(dict(r))
    for r in ok:
        r["p1_median"] = median(p1[r["key"]])
        r["saving"] = r["p1_median"] - r["loss_median"]
    return ok, sin


def saving_draws(
    races: Sequence[Row],
    p1: Mapping[Any, Sequence[float]],
    n: int = REPS,
    seed: int = SEED,
    statistic: str = "median",
) -> list[float]:
    """Sorteos del ahorro entre carreras (criterio P4-C).

    En cada uno: se sortean carreras con reposición; para cada una se **vuelve a sortear la cifra de
    P1** de su circuito remuestreando sus paradas, y el ahorro de la carrera es esa cifra menos la
    mediana de su pérdida bajo neutralización; el valor del sorteo es la mediana (o la media) de los
    ahorros. Así el intervalo arrastra la incertidumbre de P1.
    """
    if not races:
        return []
    agg = median if statistic == "median" else mean
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        picked = rng.choices(races, k=len(races))
        ahorros = []
        for r in picked:
            muestra = p1[r["key"]]
            ahorros.append(median(rng.choices(muestra, k=len(muestra))) - r["loss_median"])
        out.append(agg(ahorros))
    return out


def interval(draws: Sequence[float], ci: float = CI) -> tuple[float, float]:
    ordered = sorted(draws)
    last = len(ordered) - 1
    return (
        ordered[max(0, min(last, round((1 - ci) / 2 * last)))],
        ordered[max(0, min(last, round((1 - (1 - ci) / 2) * last)))],
    )


def summarize(
    races: Sequence[Row], p1: Mapping[Any, Sequence[float]], reps: int = REPS, seed: int = SEED
) -> dict[str, Any]:
    """Cifra entre carreras de un régimen: mediana y media de los ahorros, con intervalo."""
    if not races:
        return {"n_races": 0}
    savings = [r["saving"] for r in races]
    draws = saving_draws(races, p1, reps, seed)
    lo, hi = interval(draws)
    dmean = saving_draws(races, p1, reps, seed, statistic="mean")
    mlo, mhi = interval(dmean)
    return {
        "n_races": len(races),
        "n_stops": sum(r["n_stops"] for r in races),
        "saving_median": median(savings),
        "ci_low": lo,
        "ci_high": hi,
        "saving_mean": mean(savings),
        "mean_ci_low": mlo,
        "mean_ci_high": mhi,
        "loss_median": median(r["loss_median"] for r in races),
        "p1_median": median(r["p1_median"] for r in races),
    }


def meets_p43(races: Sequence[Row]) -> dict[str, Any]:
    """Criterio P4-3 **completo** sobre lo que entra al ahorro (30/5/3)."""
    stops = sum(r["n_stops"] for r in races)
    periods = len({p for r in races for p in r["periods"]})
    n_races = len({r["session_key"] for r in races})
    return {
        "stops": stops,
        "periods": periods,
        "races": n_races,
        "ok": stops >= MIN_STOPS and periods >= MIN_PERIODS and n_races >= MIN_RACES,
    }
