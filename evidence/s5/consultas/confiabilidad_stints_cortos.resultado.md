# confiabilidad_stints_cortos

Corrida el 2026-12-23 23:03 UTC.

| celdas | celdas_con_stint_de_1_o_2_vueltas | celdas_con_stint_de_menos_de_5 | stints | stints_de_1_o_2_vueltas | stints_de_menos_de_5 | vueltas | vueltas_en_stints_de_1_o_2 |
|---|---|---|---|---|---|---|---|
| 117 | 21 | 48 | 2007 | 25 | 78 | 41372 | 37 |

## SQL

```sql
-- Cuántas celdas de `agg_degradation` se apoyan en stints de 1 o 2 vueltas limpias, y cuánto
-- aportan esos stints. Mismas vueltas que usa `07_agg_degradation.sql`.
WITH stints AS (
  SELECT compound, circuit_key, season,
         concat_ws('-', session_key, driver_number, stint_number) AS stint_id, count(*) AS laps
  FROM pitwall.gold.fct_clean_laps
  WHERE compound IN ('SOFT', 'MEDIUM', 'HARD') AND NOT race_is_wet
  GROUP BY compound, circuit_key, season, session_key, driver_number, stint_number
),
cells AS (
  SELECT compound, circuit_key, season, count(*) AS stints,
         count_if(laps <= 2) AS stints_1_2, count_if(laps < 5) AS stints_menos_5,
         sum(laps) AS laps, sum(CASE WHEN laps <= 2 THEN laps ELSE 0 END) AS laps_en_stints_1_2
  FROM stints GROUP BY compound, circuit_key, season
)
SELECT count(*) AS celdas,
       count_if(stints_1_2 > 0) AS celdas_con_stint_de_1_o_2_vueltas,
       count_if(stints_menos_5 > 0) AS celdas_con_stint_de_menos_de_5,
       sum(stints) AS stints, sum(stints_1_2) AS stints_de_1_o_2_vueltas,
       sum(stints_menos_5) AS stints_de_menos_de_5,
       sum(laps) AS vueltas, sum(laps_en_stints_1_2) AS vueltas_en_stints_de_1_o_2
FROM cells
```
