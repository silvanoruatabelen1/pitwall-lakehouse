"""Verificación de Gold (S5) contra el workspace: recálculo, claves y coherencia con Silver.

    python exploration/s5_verify.py --profile pitwall

1. Recalcula las ocho tablas dos veces y compara conteo y suma de hashes de cada una (RNF-01).
2. Sin claves repetidas ni nulas en ninguna tabla (las claves salen de `pitwall.gold.TABLES`).
3. Coherencia de Gold con Silver y entre tablas de Gold, con conteos independientes.
4. Desglose de las vueltas excluidas, de las paradas excluidas y de la pendiente agrupada contra la
   de dentro del stint (el diagnóstico de ADR-005).
5. Exporta a `evidence/s5/` el JSON, el informe y un CSV por tabla de resultados.

No toca el bundle ni el job. Escribe `evidence/s5/verificacion.{json,md}` y
`evidence/s5/gold/*.csv`.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from databricks.sdk import WorkspaceClient
from s3_verify import query

from pitwall.gold import TABLES, statement

OUT = Path(__file__).resolve().parents[1] / "evidence" / "s5"
EXPORTED = (
    "model_params",
    "dim_circuit",
    "race_control_periods",
    "agg_pit_loss",
    "pit_loss_coverage",
    "agg_degradation",
)
RACES = (
    "SELECT session_key FROM pitwall.silver.sessions "
    "WHERE session_name = 'Race' AND NOT coalesce(is_cancelled, false)"
)


# Chequeos cuyos dos lados salen de la misma lógica: protegen de una regresión, no prueban nada más.
BY_CONSTRUCTION = {
    "pit_loss_s tiene valor exactamente cuando no hay motivo de exclusión",
    "toda parada de la cifra principal tiene pérdida",
    "toda vuelta limpia existe en Silver con la misma duración",
    "pit_loss_coverage suma las filas de pit",
    "agg_pit_loss suma las paradas",
    "agg_pit_loss suma las paradas de la cifra principal",
    "agg_degradation suma las vueltas lisas de carreras secas",
}


def scalar(w, warehouse, sql: str) -> int:
    return int(query(w, warehouse, sql)[0]["n"])


def snapshot(w, warehouse) -> dict[str, dict]:
    """Conteo y suma de hashes de cada fila: dos corridas iguales dan lo mismo."""
    result = {}
    for table in TABLES:
        row = query(
            w,
            warehouse,
            "SELECT count(*) AS n, CAST(sum(CAST(xxhash64(*) AS DECIMAL(38, 0))) AS STRING) AS h "
            f"FROM pitwall.gold.{table.name}",
        )[0]
        result[table.name] = {"rows": int(row["n"]), "hash": row["h"]}
    return result


def recompute(w, warehouse) -> None:
    for table in TABLES:
        query(w, warehouse, statement(table))


def key_report(w, warehouse) -> dict[str, dict]:
    result = {}
    for table in TABLES:
        keys = ", ".join(table.keys)
        nulls = " OR ".join(f"{k} IS NULL" for k in table.keys)
        source = f"pitwall.gold.{table.name}"
        result[table.name] = {
            "keys": list(table.keys),
            "repeated": scalar(
                w,
                warehouse,
                f"SELECT count(*) AS n FROM (SELECT {keys} FROM {source} "
                f"GROUP BY {keys} HAVING count(*) > 1)",
            ),
            "null": scalar(w, warehouse, f"SELECT count(*) AS n FROM {source} WHERE {nulls}"),
        }
    return result


def coherence_checks(w, warehouse) -> list[dict]:
    """Cada chequeo compara dos conteos. `tipo`: `construccion` si ambos lados salen de la misma
    lógica (verdadero por construcción, protege de una regresión pero no prueba corrección) o
    `independiente` si el lado de referencia sale de Silver por otro camino."""
    pairs = {
        "fct_pit_loss tiene una fila por fila de pit_stops de carrera": (
            "SELECT count(*) AS n FROM pitwall.gold.fct_pit_loss",
            f"SELECT count(*) AS n FROM pitwall.silver.pit_stops WHERE session_key IN ({RACES})",
        ),
        "pit_loss_coverage tiene una fila por carrera": (
            "SELECT count(*) AS n FROM pitwall.gold.pit_loss_coverage",
            f"SELECT count(*) AS n FROM ({RACES})",
        ),
        "dim_circuit suma las carreras": (
            "SELECT sum(races) AS n FROM pitwall.gold.dim_circuit",
            f"SELECT count(*) AS n FROM ({RACES})",
        ),
        "agg_pit_loss suma las paradas": (
            "SELECT sum(n_stops_total) AS n FROM pitwall.gold.agg_pit_loss",
            "SELECT count(*) AS n FROM pitwall.gold.fct_pit_loss",
        ),
        "agg_pit_loss suma las paradas de la cifra principal": (
            "SELECT sum(n_stops_main) AS n FROM pitwall.gold.agg_pit_loss",
            "SELECT count_if(in_main_figure) AS n FROM pitwall.gold.fct_pit_loss",
        ),
        "pit_loss_coverage suma las filas de pit": (
            "SELECT sum(pit_rows) AS n FROM pitwall.gold.pit_loss_coverage",
            "SELECT count(*) AS n FROM pitwall.gold.fct_pit_loss",
        ),
        "pit_loss_s tiene valor exactamente cuando no hay motivo de exclusión": (
            "SELECT count_if(pit_loss_s IS NOT NULL) AS n FROM pitwall.gold.fct_pit_loss",
            "SELECT count_if(exclusion_reason IS NULL) AS n FROM pitwall.gold.fct_pit_loss",
        ),
        "toda parada de la cifra principal tiene pérdida": (
            "SELECT count_if(in_main_figure AND pit_loss_s IS NULL) AS n "
            "FROM pitwall.gold.fct_pit_loss",
            "SELECT 0 AS n",
        ),
        "agg_degradation suma las vueltas lisas de carreras secas": (
            "SELECT sum(n_laps) AS n FROM pitwall.gold.agg_degradation",
            "SELECT count(*) AS n FROM pitwall.gold.fct_clean_laps "
            "WHERE compound IN ('SOFT', 'MEDIUM', 'HARD') AND NOT race_is_wet",
        ),
        "toda vuelta limpia existe en Silver con la misma duración": (
            "SELECT count(*) AS n FROM pitwall.gold.fct_clean_laps c "
            "JOIN pitwall.silver.laps l ON l.session_key = c.session_key "
            "AND l.driver_number = c.driver_number AND l.lap_number = c.lap_number "
            "AND l.lap_duration = c.lap_duration",
            "SELECT count(*) AS n FROM pitwall.gold.fct_clean_laps",
        ),
        "períodos SAFETY_CAR = mensajes SAFETY CAR DEPLOYED de carrera": (
            "SELECT count(*) AS n FROM pitwall.gold.race_control_periods "
            "WHERE period_type = 'SAFETY_CAR'",
            "SELECT count(*) AS n FROM pitwall.silver.race_control c "
            "JOIN pitwall.silver.sessions s USING (session_key) WHERE s.session_name = 'Race' "
            "AND upper(c.message) RLIKE '^SAFETY CAR DEPLOYED'",
        ),
        "períodos VIRTUAL_SAFETY_CAR = mensajes VIRTUAL SAFETY CAR DEPLOYED de carrera": (
            "SELECT count(*) AS n FROM pitwall.gold.race_control_periods "
            "WHERE period_type = 'VIRTUAL_SAFETY_CAR'",
            "SELECT count(*) AS n FROM pitwall.silver.race_control c "
            "JOIN pitwall.silver.sessions s USING (session_key) WHERE s.session_name = 'Race' "
            "AND upper(c.message) RLIKE '^(VIRTUAL SAFETY CAR|VSC) DEPLOYED'",
        ),
    }
    checks = []
    for name, (got_sql, want_sql) in pairs.items():
        got, want = scalar(w, warehouse, got_sql), scalar(w, warehouse, want_sql)
        kind = "construccion" if name in BY_CONSTRUCTION else "independiente"
        checks.append(
            {"check": name, "tipo": kind, "gold": got, "referencia": want, "ok": got == want}
        )
    return checks


def breakdowns(w, warehouse) -> dict:
    laps_total = scalar(
        w,
        warehouse,
        f"SELECT count(*) AS n FROM pitwall.silver.laps WHERE session_key IN ({RACES})",
    )
    clean = scalar(w, warehouse, "SELECT count(*) AS n FROM pitwall.gold.fct_clean_laps")
    independent = query(
        w,
        warehouse,
        f"""SELECT
  count_if(lap_number = 1) AS vuelta_1,
  count_if(lap_number > 1 AND date_start IS NULL) AS sin_date_start,
  count_if(lap_number > 1 AND date_start IS NOT NULL
           AND (lap_duration IS NULL OR lap_duration NOT BETWEEN 60 AND 200)) AS duracion_fuera,
  count_if(lap_number > 1 AND date_start IS NOT NULL AND lap_duration BETWEEN 60 AND 200
           AND is_pit_out_lap) AS salida_de_boxes
FROM pitwall.silver.laps WHERE session_key IN ({RACES})""",
    )[0]
    stops = query(
        w,
        warehouse,
        """SELECT coalesce(exclusion_reason, 'valida') AS motivo, count(*) AS paradas
FROM pitwall.gold.fct_pit_loss GROUP BY 1 ORDER BY 2 DESC""",
    )
    main = query(
        w,
        warehouse,
        """SELECT count(*) AS n_total, count_if(is_valid) AS n_validas,
  count_if(is_valid AND under_neutralization) AS neutralizadas,
  count_if(is_valid AND race_is_wet AND NOT under_neutralization) AS carrera_mojada,
  count_if(is_valid AND is_consecutive) AS consecutivas,
  count_if(is_valid AND NOT has_tyre_change) AS sin_cambio_de_stint,
  count_if(is_valid AND lane_over_60s) AS carril_mayor_60s,
  count_if(in_main_figure) AS cifra_principal,
  round(median(CASE WHEN in_main_figure THEN pit_loss_s END), 2) AS mediana_s,
  round(min(CASE WHEN in_main_figure THEN pit_loss_s END), 2) AS min_s,
  round(max(CASE WHEN in_main_figure THEN pit_loss_s END), 2) AS max_s
FROM pitwall.gold.fct_pit_loss""",
    )[0]
    sensitivity = query(
        w,
        warehouse,
        """WITH b AS (
  SELECT f.pit_loss_s, f.in_lap_duration + f.out_lap_duration AS laps_s,
    (SELECT median(c.lap_duration) FROM pitwall.gold.fct_clean_laps c
      WHERE c.session_key = f.session_key AND c.driver_number = f.driver_number
        AND c.stint_number = f.stint_before) AS median_before,
    (SELECT median(c.lap_duration) FROM pitwall.gold.fct_clean_laps c
      WHERE c.session_key = f.session_key AND c.driver_number = f.driver_number
        AND c.stint_number = f.stint_after) AS median_after
  FROM pitwall.gold.fct_pit_loss f WHERE f.in_main_figure
), d AS (
  SELECT pit_loss_s, laps_s - median_before - median_after AS alt
  FROM b WHERE median_before IS NOT NULL AND median_after IS NOT NULL
)
SELECT count(*) AS paradas, round(median(pit_loss_s), 2) AS mediana_actual_s,
       round(median(alt), 2) AS mediana_alternativa_s,
       round(median(abs(pit_loss_s - alt)), 2) AS dif_mediana_por_parada_s,
       round(percentile(abs(pit_loss_s - alt), 0.95), 2) AS dif_p95_por_parada_s
FROM d""",
    )[0]
    entry = query(
        w,
        warehouse,
        """SELECT count(*) AS pasos, count_if(NOT entry_in_lap) AS entrada_fuera_de_L,
       count_if(NOT entry_in_lap AND in_main_figure) AS entrada_fuera_de_L_en_cifra_principal
FROM pitwall.gold.fct_pit_loss""",
    )[0]
    slopes = query(
        w,
        warehouse,
        """WITH dry AS (
  SELECT compound, lap_duration, tyre_age,
         concat_ws('-', session_key, driver_number, stint_number) AS stint_id
  FROM pitwall.gold.fct_clean_laps
  WHERE compound IN ('SOFT', 'MEDIUM', 'HARD') AND NOT race_is_wet
), pooled AS (
  SELECT compound, regr_slope(lap_duration, tyre_age) AS pendiente_agrupada
  FROM dry GROUP BY compound
), centered AS (
  SELECT compound,
         tyre_age - avg(tyre_age) OVER (PARTITION BY stint_id) AS age_c,
         lap_duration - avg(lap_duration) OVER (PARTITION BY stint_id) AS duration_c
  FROM dry
), within_all AS (
  SELECT compound, regr_slope(duration_c, age_c) AS dentro_del_stint_todas
  FROM centered GROUP BY compound
), cells AS (
  SELECT compound, count(*) AS celdas, count_if(is_reliable) AS celdas_confiables,
         median(slope_s_per_lap) AS mediana_dentro_del_stint,
         median(CASE WHEN is_reliable THEN slope_s_per_lap END) AS mediana_confiables
  FROM pitwall.gold.agg_degradation GROUP BY compound
)
SELECT p.compound, round(p.pendiente_agrupada, 4) AS agrupada_sin_centrar,
       round(a.dentro_del_stint_todas, 4) AS dentro_del_stint_todas_las_vueltas,
       round(c.mediana_dentro_del_stint, 4) AS dentro_del_stint_mediana_celdas,
       round(c.mediana_confiables, 4) AS dentro_del_stint_mediana_confiables,
       c.celdas, c.celdas_confiables
FROM pooled p JOIN within_all a USING (compound) JOIN cells c USING (compound)
ORDER BY p.compound""",
    )
    return {
        "laps": {
            "vueltas_en_silver": laps_total,
            "vueltas_limpias": clean,
            "excluidas": laps_total - clean,
            "conteos_independientes": independent,
            "otras": (
                "el resto de las excluidas es neutralización, relanzamiento, entrada a boxes o "
                "vuelta sin un stint que la cubra"
            ),
        },
        "stops_by_reason": stops,
        "stops_main_figure": main,
        "baseline_sensitivity": sensitivity,
        "entry_outside_lap": entry,
        "slopes": slopes,
    }


def export_tables(w, warehouse) -> list[str]:
    folder = OUT / "gold"
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for name in EXPORTED:
        rows = query(w, warehouse, f"SELECT * FROM pitwall.gold.{name} ORDER BY 1, 2")
        if not rows:
            written.append(f"{name}.csv (vacía, no se escribió)")
            continue
        path = folder / f"{name}.csv"
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        written.append(f"{name}.csv ({len(rows)} filas)")
    return written


def table(rows: list[dict]) -> str:
    if not rows:
        return "(vacío)\n"
    head = list(rows[0])
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(str(r[c]) for c in head) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def render(report: dict) -> str:
    first, second = report["recompute"]["first"], report["recompute"]["second"]
    rows = [
        {
            "tabla": name,
            "filas_1": first[name]["rows"],
            "filas_2": second[name]["rows"],
            "hash_igual": first[name]["hash"] == second[name]["hash"],
        }
        for name in first
    ]
    keys = [
        {"tabla": n, "clave": ", ".join(v["keys"]), "repetidas": v["repeated"], "nulas": v["null"]}
        for n, v in report["keys"].items()
    ]
    parts = [
        "# Verificación de Gold (S5)\n",
        "Generado por `exploration/s5_verify.py`. Todos los chequeos pasaron."
        if report["ok"]
        else "**Hay chequeos fallidos.**",
        "\n## 1. Recálculo completo dos veces (RNF-01, CA-06)\n",
        table(rows),
        "\n## 2. Claves\n",
        table(keys),
        "\n## 3. Coherencia con Silver y entre tablas\n",
        table(report["coherence"]),
        "\n## 4. Vueltas\n",
        table([report["breakdowns"]["laps"]["conteos_independientes"]]),
        f"Vueltas en Silver (carreras): {report['breakdowns']['laps']['vueltas_en_silver']}; "
        f"limpias: {report['breakdowns']['laps']['vueltas_limpias']}; "
        f"excluidas: {report['breakdowns']['laps']['excluidas']}. "
        f"{report['breakdowns']['laps']['otras'].capitalize()}.\n",
        "\n## 5. Paradas\n",
        table(report["breakdowns"]["stops_by_reason"]),
        "\nMuestra principal y por qué paradas válidas quedaron fuera de ella:\n",
        table([report["breakdowns"]["stops_main_figure"]]),
        "\nSensibilidad de la línea base: restar la mediana de cada stint por separado "
        "(entrada + salida - antes - después) en vez de dos veces la mediana de los dos juntos:\n",
        table([report["breakdowns"]["baseline_sensitivity"]]),
        "\nPasos cuya entrada estimada (`pit.date - lane_duration`) cae fuera de la vuelta L:\n",
        table([report["breakdowns"]["entry_outside_lap"]]),
        "\n## 6. Pendiente agrupada contra pendiente dentro del stint (ADR-005)\n",
        table(report["breakdowns"]["slopes"]),
        "\n## 7. Exportado a `evidence/s5/gold/`\n",
        "\n".join(f"- {item}" for item in report["exported"]) + "\n",
    ]
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    args = parser.parse_args()
    w = WorkspaceClient(profile=args.profile)
    warehouse = next(iter(w.warehouses.list())).id

    recompute(w, warehouse)
    first = snapshot(w, warehouse)
    recompute(w, warehouse)
    second = snapshot(w, warehouse)
    keys = key_report(w, warehouse)
    coherence = coherence_checks(w, warehouse)
    breakdown = breakdowns(w, warehouse)
    exported = export_tables(w, warehouse)

    ok = (
        first == second
        and all(v["repeated"] == 0 and v["null"] == 0 for v in keys.values())
        and all(c["ok"] for c in coherence)
    )
    report = {
        "ok": ok,
        "recompute": {"first": first, "second": second},
        "keys": keys,
        "coherence": coherence,
        "breakdowns": breakdown,
        "exported": exported,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "verificacion.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (OUT / "verificacion.md").write_text(render(report), encoding="utf-8")
    print(render(report))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
