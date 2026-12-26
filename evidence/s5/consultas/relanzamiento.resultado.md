# relanzamiento

Corrida el 2026-12-23 23:00 UTC.

| grupo | vuelta_tras_el_cierre | carrera_mojada | vueltas | p25 | p50 | p75 |
|---|---|---|---|---|---|---|
| auto_de_seguridad_relanzamiento_o_roja | 1 | false | 342 | 1.0077 | 1.019 | 1.0396 |
| auto_de_seguridad_relanzamiento_o_roja | 2 | false | 356 | 0.9986 | 1.0058 | 1.0191 |
| auto_de_seguridad_relanzamiento_o_roja | 3 | false | 374 | 0.9973 | 1.0018 | 1.0125 |
| auto_de_seguridad_relanzamiento_o_roja | 1 | true | 161 | 1.0489 | 1.0815 | 1.1882 |
| auto_de_seguridad_relanzamiento_o_roja | 2 | true | 195 | 1.0192 | 1.0397 | 1.1143 |
| auto_de_seguridad_relanzamiento_o_roja | 3 | true | 197 | 1.0051 | 1.033 | 1.092 |
| virtual | 1 | false | 251 | 0.9949 | 1.0003 | 1.0154 |
| virtual | 2 | false | 265 | 0.9953 | 1.0 | 1.0074 |
| virtual | 3 | false | 267 | 0.997 | 1.0006 | 1.0091 |
| virtual | 1 | true | 6 | 1.0313 | 1.1961 | 1.233 |
| virtual | 2 | true | 6 | 1.1156 | 1.3931 | 1.4075 |
| virtual | 3 | true | 6 | 1.2574 | 1.3957 | 1.4898 |

## SQL

```sql
-- Efecto de la vuelta de relanzamiento: cuánto más lentas salen las primeras vueltas que arrancan
-- después de que termina un período de neutralización, frente a la mediana de las vueltas limpias
-- del mismo stint (S5, `03_fct_clean_laps.sql` descarta la primera con esta medición).
--
-- Para cada piloto y período de `race_control_periods`, las vueltas 1, 2 y 3 que arrancan en el
-- instante en que termina el período o después. Se descartan las vueltas de salida de boxes, las que
-- tienen una fila de `pit`, las de duración fuera de `model_params` y las que no cubre exactamente
-- un stint. Referencia: mediana de las vueltas de `fct_clean_laps` del mismo piloto y stint
-- (que ya no incluye la de relanzamiento), con al menos 5 vueltas. `grupo` junta auto de
-- seguridad, relanzamiento detrás del auto y roja contra el virtual.
WITH p AS (
  SELECT max(CASE WHEN name = 'lap_duration_min_s' THEN value END) AS min_s,
         max(CASE WHEN name = 'lap_duration_max_s' THEN value END) AS max_s
  FROM pitwall.gold.model_params
),
races AS (
  SELECT session_key FROM pitwall.silver.sessions
  WHERE session_name = 'Race' AND NOT coalesce(is_cancelled, false)
),
wet AS (
  SELECT session_key, bool_or(race_is_wet) AS race_is_wet
  FROM pitwall.gold.fct_clean_laps GROUP BY session_key
),
after_period AS (
  SELECT l.session_key, l.driver_number, l.lap_number, l.lap_duration, l.is_pit_out_lap,
         d.period_type, d.start_ts,
         row_number() OVER (PARTITION BY d.session_key, d.period_type, d.start_ts, l.driver_number
                            ORDER BY l.date_start) AS k
  FROM pitwall.silver.laps l
  JOIN pitwall.gold.race_control_periods d
    ON d.session_key = l.session_key AND l.date_start >= d.end_ts
  WHERE l.session_key IN (SELECT session_key FROM races) AND l.date_start IS NOT NULL
),
with_stint AS (
  SELECT a.*, s.stint_number,
         count(s.stint_number) OVER (PARTITION BY a.session_key, a.driver_number, a.lap_number,
                                     a.period_type, a.start_ts) AS stints_covering
  FROM after_period a
  LEFT JOIN pitwall.silver.stints s
    ON s.session_key = a.session_key AND s.driver_number = a.driver_number
   AND a.lap_number BETWEEN s.lap_start AND s.lap_end
  WHERE a.k <= 3
),
reference AS (
  SELECT session_key, driver_number, stint_number,
         median(lap_duration) AS stint_median, count(*) AS stint_laps
  FROM pitwall.gold.fct_clean_laps
  GROUP BY session_key, driver_number, stint_number
),
ratios AS (
  SELECT w.*, w.lap_duration / r.stint_median AS ratio
  FROM with_stint w
  CROSS JOIN p
  JOIN reference r
    ON r.session_key = w.session_key AND r.driver_number = w.driver_number
   AND r.stint_number = w.stint_number
  WHERE w.stints_covering = 1 AND r.stint_laps >= 5
    AND NOT coalesce(w.is_pit_out_lap, false)
    AND w.lap_duration BETWEEN p.min_s AND p.max_s
    AND NOT EXISTS (
      SELECT 1 FROM pitwall.silver.pit_stops q
      WHERE q.session_key = w.session_key AND q.driver_number = w.driver_number
        AND q.lap_number = w.lap_number)
)
SELECT
  CASE WHEN r.period_type = 'VIRTUAL_SAFETY_CAR' THEN 'virtual'
       ELSE 'auto_de_seguridad_relanzamiento_o_roja' END AS grupo,
  r.k AS vuelta_tras_el_cierre,
  coalesce(w.race_is_wet, false) AS carrera_mojada,
  count(*) AS vueltas,
  round(percentile(r.ratio, 0.25), 4) AS p25,
  round(percentile(r.ratio, 0.50), 4) AS p50,
  round(percentile(r.ratio, 0.75), 4) AS p75
FROM ratios r
LEFT JOIN wet w ON w.session_key = r.session_key
GROUP BY 1, 2, 3
ORDER BY 1, 3, 2
```
