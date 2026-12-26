# confiabilidad_umbral

Corrida el 2026-12-23 23:03 UTC.

| minimo_vueltas_por_stint | celdas | confiables |
|---|---|---|
| 1 | 117 | 90 |
| 3 | 116 | 90 |
| 5 | 113 | 90 |
| 8 | 106 | 89 |
| 10 | 106 | 88 |

## SQL

```sql
-- Celdas confiables (>= 60 vueltas y >= 5 stints, `model_params`) si sólo contaran los stints con
-- al menos `minimo_vueltas_por_stint` vueltas limpias. Con 1 se reproduce `agg_degradation`.
WITH stints AS (
  SELECT compound, circuit_key, season, count(*) AS laps
  FROM pitwall.gold.fct_clean_laps
  WHERE compound IN ('SOFT', 'MEDIUM', 'HARD') AND NOT race_is_wet
  GROUP BY compound, circuit_key, season, session_key, driver_number, stint_number
),
minimums AS (SELECT explode(array(1, 3, 5, 8, 10)) AS minimo_vueltas_por_stint),
cells AS (
  SELECT m.minimo_vueltas_por_stint, s.compound, s.circuit_key, s.season,
         count(*) AS stints, sum(s.laps) AS laps
  FROM stints s CROSS JOIN minimums m
  WHERE s.laps >= m.minimo_vueltas_por_stint
  GROUP BY m.minimo_vueltas_por_stint, s.compound, s.circuit_key, s.season
)
SELECT minimo_vueltas_por_stint, count(*) AS celdas,
       count_if(laps >= 60 AND stints >= 5) AS confiables
FROM cells GROUP BY minimo_vueltas_por_stint ORDER BY minimo_vueltas_por_stint
```
