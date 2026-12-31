# ruff: noqa: E501  (script de evidencia: líneas de impresión largas a propósito)
"""Calcula P4 y P5 a partir de los JSON que bajan las consultas de `p4_p5_consultas.sql`.

Uso: `python p4_p5_calculo.py <carpeta con los JSON>`. Imprime todas las cifras de `p4.md` y `p5.md`.
Necesita numpy y statsmodels (la pendiente común de P5 sale de `pitwall.p2.fit_race_common`); el resto
es biblioteca estándar. Semilla fija: los intervalos salen idénticos.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean, median

from pitwall import p2, p4, p5

D = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def rows(name: str) -> list[dict]:
    d = json.loads((D / name).read_text(encoding="utf-8"))
    return [dict(zip(d["cols"], r, strict=True)) for r in d["rows"]]


def num(x):
    return None if x is None else float(x)


def ent(x):
    return None if x is None else int(x)


def flag(x):
    return None if x is None else x in (True, "true", "True")


def ts(x):
    return None if x is None else datetime.fromisoformat(x.replace("Z", "+00:00"))


def cargar_paradas() -> list[dict]:
    out = []
    for r in rows("d_stops.json"):
        out.append(
            {
                "session_key": ent(r["session_key"]),
                "driver_number": ent(r["driver_number"]),
                "lap_number": ent(r["lap_number"]),
                "season": ent(r["season"]),
                "circuit_short_name": r["circuit_short_name"],
                "pit_date": ts(r["pit_date"]),
                "lane_duration": num(r["lane_duration"]),
                "in_lap_duration": num(r["in_lap_duration"]),
                "out_lap_duration": num(r["out_lap_duration"]),
                "pit_loss_s": num(r["pit_loss_s"]),
                "is_valid": flag(r["is_valid"]),
                "race_is_wet": flag(r["race_is_wet"]),
                "under_red": flag(r["under_red"]),
                "neutralization_window": r["neutralization_window"],
                "neutralization_at_entry": r["neutralization_at_entry"],
                "in_main_figure": flag(r["in_main_figure"]),
                "period_start": r["period_start"],
            }
        )
    return out


def cargar_vueltas(season: int) -> dict:
    return {
        (ent(r["session_key"]), ent(r["driver_number"]), ent(r["lap_number"])): (
            num(r["lap_duration"]),
            flag(r["is_pit_out_lap"]),
        )
        for r in rows(f"d_laps{season}.json")
    }


def p4_resumen(titulo, carreras_reg, p1, etiqueta=""):
    ok, sin = p4.with_p1(carreras_reg, p1)
    print(f"  {titulo}{etiqueta}: carreras con 3+ refs {len(carreras_reg)}, con P1: {len(ok)}")
    if sin:
        print("    sin cifra de P1:", [(r["circuit"], r["season"], r["n_stops"]) for r in sin])
    return ok


def main() -> None:
    paradas = cargar_paradas()
    vueltas: dict = {}
    for y in (2024, 2025, 2026):
        vueltas.update(cargar_vueltas(y))
    s2425 = [s for s in paradas if s["season"] in (2024, 2025)]
    principal = [s for s in s2425 if s["in_main_figure"]]
    p1 = p4.p1_samples(principal)

    print("=== P4 · 2024-2025")
    print(
        "usables por régimen:",
        dict(Counter(s["neutralization_at_entry"] for s in s2425 if p4.is_usable(s))),
    )
    perdidas, descartes = p4.stop_losses(s2425, vueltas)
    print("con 3+ referencias:", dict(Counter(x["regime"] for x in perdidas)), dict(descartes))
    por_carrera = p4.by_race(perdidas)
    sin_ref = Counter((s["circuit_short_name"], s["season"]) for s in s2425 if p4.is_usable(s))
    sin_ref -= Counter((x["circuit"], x["season"]) for x in perdidas)
    print("paradas sin 3 referencias por circuito y año:", dict(sin_ref))
    sorteos = {}
    for reg in p4.REGIMES:
        ok = p4_resumen(reg, [r for r in por_carrera if r["regime"] == reg], p1)
        for r in ok:
            print(
                f"    {r['circuit']:<18}{r['season']} n={r['n_stops']:>2} pérdida {r['loss_median']:6.2f}"
                f" P1 {r['p1_median']:6.2f} ahorro {r['saving']:6.2f}"
            )
        print("    P4-3:", p4.meets_p43(ok))
        print("    TODAS:", p4.summarize(ok, p1))
        sl = [r for r in ok if r["circuit"] != "Lusail"]
        print("    SIN LUSAIL:", p4.meets_p43(sl), p4.summarize(sl, p1))
        t3 = [r for r in ok if r["n_stops"] >= 3]
        print("    3+ PARADAS:", p4.meets_p43(t3), p4.summarize(t3, p1))
        pos = [r for r in ok if r["loss_median"] >= 0]
        print(
            "    (posterior al resultado) sin carreras de pérdida negativa:",
            p4.meets_p43(pos),
            p4.summarize(pos, p1),
        )
        sorteos[reg] = p4.saving_draws(ok, p1, p5.DRAWS, p5.SEED)
    print(
        "paradas con pérdida negativa:",
        dict(Counter((x["regime"], x["loss"] < 0) for x in perdidas)),
    )

    print("\n=== P4 · 2026 aparte")
    excl = {ent(r["session_key"]) for r in rows("d_rc2026.json")}
    s26 = [s for s in paradas if s["season"] == 2026]
    print(
        "carreras de 2026 con paradas:",
        len({s["session_key"] for s in s26}),
        "excluidas:",
        len({s["session_key"] for s in s26} & excl),
    )
    s26x = [s for s in s26 if s["session_key"] not in excl]
    p1_26 = p4.p1_samples([s for s in s26x if s["in_main_figure"]], pooled_seasons=False)
    perdidas26, desc26 = p4.stop_losses(s26x, vueltas)
    print("con 3+ referencias:", dict(Counter(x["regime"] for x in perdidas26)), dict(desc26))
    for reg in p4.REGIMES:
        ok = p4_resumen(
            reg,
            [r for r in p4.by_race(perdidas26, pooled_seasons=False) if r["regime"] == reg],
            p1_26,
            " (2026)",
        )
        if ok:
            print("    P4-3:", p4.meets_p43(ok), p4.summarize(ok, p1_26))

    print("\n=== P5 · tasa de desgaste (pendiente común)")
    por_sesion = defaultdict(list)
    meta, edades = {}, []
    for r in rows("d_clean.json"):
        sk = ent(r["session_key"])
        meta[sk] = (r["circuit_short_name"], ent(r["season"]))
        edades.append(num(r["tyre_age"]))
        por_sesion[sk].append(
            p2.Lap(
                ent(r["driver_number"]),
                ent(r["lap_number"]),
                ent(r["stint_number"]),
                r["compound"],
                num(r["tyre_age"]),
                num(r["lap_duration"]),
            )
        )
    ajustes = {sk: p2.fit_race_common(p2.filter_slow_laps(v)) for sk, v in por_sesion.items()}
    ok5 = {k: v for k, v in ajustes.items() if v.estimable}
    pend = [v.slope_s_per_lap for v in ok5.values()]
    ses = [v.std_error for v in ok5.values()]
    mu, sd = p5.general_rate(pend)
    print(
        f"carreras secas {len(ajustes)}, estimadas {len(ok5)}; media {mu:.4f} sd {sd:.4f} mediana {median(pend):.4f}; negativas {sum(1 for x in pend if x < 0)}; se mediano {median(ses):.4f}"
    )
    print(
        "coeficiente de vuelta negativo en",
        sum(1 for v in ok5.values() if v.lap_coef_s < 0),
        "de",
        len(ok5),
    )
    print(
        "variación propia de la edad, mediana:",
        round(median(v.independent_variation for v in ok5.values()), 3),
    )
    for y in (2024, 2025):
        s = [v.slope_s_per_lap for k, v in ok5.items() if meta[k][1] == y]
        print(f"  {y}: {len(s)} carreras, media {mean(s):.4f}, mediana {median(s):.4f}")
    print("heterogeneidad:", p5.heterogeneity(pend, ses))
    circ = defaultdict(dict)
    for k, v in ok5.items():
        circ[meta[k][0]][meta[k][1]] = v
    ambos = sorted(c for c, d in circ.items() if 2024 in d and 2025 in d)
    rep = p5.replication(
        [circ[c][2024].slope_s_per_lap for c in ambos],
        [circ[c][2025].slope_s_per_lap for c in ambos],
        [circ[c][2024].std_error for c in ambos],
        [circ[c][2025].std_error for c in ambos],
    )
    print(f"replicabilidad ({len(ambos)} circuitos):", rep)
    for c in ambos:
        a, b = circ[c][2024], circ[c][2025]
        print(
            f"  {c:<20} 2024 {a.slope_s_per_lap:7.4f} (se {a.std_error:.4f})  2025 {b.slope_s_per_lap:7.4f} (se {b.std_error:.4f})"
        )

    print(
        "\n=== P5 · cuándo conviene (tasa general: la tasa no replica)"
        if not rep["replicates"]
        else "\n=== P5 (la tasa replica: por circuito)"
    )
    tope = p5.age_limit(edades)
    print(f"percentil 95 de las edades: {tope:.1f}; máxima observada: {max(edades):.0f}")
    por_carrera_p1 = defaultdict(list)
    for s in principal:
        por_carrera_p1[s["session_key"]].append(s["pit_loss_s"])
    lv = p5.cluster_median_draws(list(por_carrera_p1.values()), seed=p5.SEED + 1)
    tasa = p5.normal_draws(mu, sd, p5.DRAWS, p5.SEED + 2)
    escenarios = {"verde": p5.Scenario(tasa, lv, tope)}
    for reg, nombre in ((p4.SAFETY_CAR, "auto de seguridad"), (p4.VIRTUAL, "virtual")):
        escenarios[nombre] = p5.Scenario(
            tasa, [a - b for a, b in zip(lv, sorteos[reg], strict=True)], tope
        )
    for nombre, sc in escenarios.items():
        lo, hi = p4.interval(sc.loss)
        print(f"\n{nombre}: pérdida mediana {median(sc.loss):.2f} IC [{lo:.2f}, {hi:.2f}]")
        for a in (10, 20, 30):
            be, th = sc.break_even(a), sc.thresholds(a)
            print(
                f"  edad {a}: N* {be['median']:.1f} [{be['low']:.1f}, {be['high']:.1f}] (tasa>0 en {100 * be['share_rate_positive']:.0f}%);"
                f" conviene desde {th['conviene_desde']}, no conviene hasta {th['no_conviene_hasta']}; rango N<={int(tope - a)}"
            )
        g = sc.grid()
        print("  grilla:", g["total"], g["resumen"])
        print("  por edad:", g["por_edad"])

    print(
        "\n=== P5 · sensibilidad POSTERIOR AL RESULTADO: error de la media, no dispersión entre carreras"
    )
    print(
        "(no es la incertidumbre que corresponde a una carrera nueva; sólo muestra qué la bloquea)"
    )
    tasa_media = p5.normal_draws(mu, sd / len(pend) ** 0.5, p5.DRAWS, p5.SEED + 2)
    print(
        f"  tasa con error de la media: {mu:.4f} +- {sd / len(pend) ** 0.5:.4f}; sorteos con tasa<=0 usando la dispersión entre carreras: {sum(1 for x in tasa if x <= 0)} de {p5.DRAWS}"
    )
    for nombre, sc in escenarios.items():
        libre = p5.Scenario(tasa_media, sc.loss, float("inf"))
        for a in (10, 20, 30):
            th = libre.thresholds(a)
            print(
                f"  {nombre}, edad {a}: conviene desde {th['conviene_desde']}, no conviene hasta {th['no_conviene_hasta']} (sin tope de rango)"
            )
        print("  grilla en rango:", p5.Scenario(tasa_media, sc.loss, tope).grid()["resumen"])

    print("\n=== P5 · contraste descriptivo (2024-2025)")
    laps_por = defaultdict(lambda: defaultdict(list))
    total = defaultdict(int)
    for y in (2024, 2025):
        for r in rows(f"d_laps{y}.json"):
            sk, d, n = ent(r["session_key"]), ent(r["driver_number"]), ent(r["lap_number"])
            laps_por[sk][d].append((n, ts(r["date_start"]), num(r["lap_duration"])))
            if num(r["lap_duration"]) is not None:
                total[sk] = max(total[sk], n)
    stints_por = defaultdict(lambda: defaultdict(list))
    for r in rows("d_stints.json"):
        stints_por[ent(r["session_key"])][ent(r["driver_number"])].append(
            (
                ent(r["stint_number"]),
                r["compound"],
                ent(r["lap_start"]) or 0,
                ent(r["lap_end"]) if r["lap_end"] is not None else 999,
                ent(r["tyre_age_at_start"]) or 0,
            )
        )
    periodos = defaultdict(list)
    for r in rows("d_periods.json"):
        periodos[ent(r["session_key"])].append(
            (r["period_type"], ts(r["start_ts"]), ts(r["end_ts"]))
        )
    entradas = defaultdict(list)
    for s in s2425:
        if s["pit_date"] is not None and s["lane_duration"] is not None:
            entradas[(s["session_key"], s["driver_number"])].append(
                s["pit_date"] - timedelta(seconds=s["lane_duration"])
            )
    monaco25 = {sk for sk, (c, y) in meta.items() if c == "Monte Carlo" and y == 2025}
    casos, saltados = [], Counter()
    for sk in set(meta) - monaco25:
        rojas = [(a, b) for t, a, b in periodos[sk] if t == "RED_FLAG"]
        for tipo, a, b in periodos[sk]:
            if tipo not in (p4.SAFETY_CAR, p4.VIRTUAL):
                continue
            if any(a < rb and ra < b for ra, rb in rojas):
                saltados["período que se solapa con una roja"] += 1
                continue
            nombre = "auto de seguridad" if tipo == p4.SAFETY_CAR else "virtual"
            for d, lp in laps_por[sk].items():
                est = p5.state_at(a, lp, stints_por[sk][d])
                if est is None:
                    saltados["piloto fuera de carrera"] += 1
                    continue
                if not p5.two_compounds_used(est["used"]):
                    saltados["todavía no había cumplido con los dos compuestos"] += 1
                    continue
                n = total[sk] - est["lap"]
                if n < 1:
                    saltados["sin vueltas por delante"] += 1
                    continue
                paro = any(a <= e < b for e in entradas[(sk, d)])
                casos.append((nombre, escenarios[nombre].decide(est["age"], n), paro))
    print("casos:", len(casos), dict(saltados))
    for nombre, fila in p5.contrast_table(casos).items():
        print(" ", nombre, {k: v for k, v in fila.items() if v})


if __name__ == "__main__":
    main()
