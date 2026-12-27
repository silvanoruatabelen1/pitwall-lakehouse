-- Cobertura de `pit` y de `laps` por carrera, y qué fue pasando con sus paradas (CA-03).
--   pit_status: 'sin_datos' ni filas de `pit` ni vueltas de salida (una carrera sin paradas, o sin
--                          vueltas: no se puede decir que la cobertura sea completa),
--               'sin_pit'  hay vueltas de salida y ninguna fila de `pit` (DQ-07),
--               'parcial'  hay vueltas de salida (desde la 2) sin fila de `pit` en la vuelta
--                          anterior, que es lo que deja una cobertura parcial,
--               'completa' ninguna de las dos.
--   laps_missing: huecos en `lap_number` por piloto (máximo menos filas). Miami 2025 pierde 24 de
--                 57 vueltas por piloto en la propia fuente y eso lo ve esta columna, no `pit`.
CREATE OR REPLACE TABLE pitwall.gold.pit_loss_coverage AS
WITH races AS (
  SELECT session_key, year AS season, circuit_key, circuit_short_name
  FROM pitwall.silver.sessions
  -- Sólo carreras que ya terminaron: OpenF1 publica el calendario del año siguiente y esas
  -- sesiones llegan al catálogo sin vueltas ni paradas.
  WHERE session_name = 'Race' AND NOT coalesce(is_cancelled, false)
    AND date_end <= current_timestamp()
),
per_driver AS (
  SELECT session_key, driver_number, count(*) AS rows_, max(lap_number) AS last_lap
  FROM pitwall.silver.laps
  GROUP BY session_key, driver_number
),
laps_cov AS (
  SELECT session_key, count(*) AS drivers_with_laps, sum(rows_) AS laps_rows,
         sum(last_lap - rows_) AS laps_missing
  FROM per_driver
  GROUP BY session_key
),
exits AS (
  SELECT l.session_key,
         count_if(l.is_pit_out_lap AND l.lap_number >= 2) AS out_laps,
         count_if(l.is_pit_out_lap AND l.lap_number >= 2 AND q.lap_number IS NULL)
           AS out_laps_without_pit
  FROM pitwall.silver.laps l
  LEFT JOIN pitwall.silver.pit_stops q
    ON q.session_key = l.session_key AND q.driver_number = l.driver_number
   AND q.lap_number = l.lap_number - 1
  GROUP BY l.session_key
),
drivers AS (
  SELECT session_key, count(*) AS drivers FROM pitwall.silver.drivers GROUP BY session_key
),
stops AS (
  SELECT
    session_key,
    count(*) AS pit_rows,
    count_if(exit_lap_marked) AS pit_rows_exit_marked,
    count_if(is_valid) AS stops_valid,
    count_if(under_red) AS stops_red,
    count_if(is_valid AND under_neutralization) AS stops_neutralized,
    count_if(lane_over_60s) AS stops_lane_over_60s,
    count_if(is_consecutive) AS stops_consecutive,
    count_if(NOT has_tyre_change) AS stops_without_tyre_change,
    count_if(in_main_figure) AS stops_main,
    count_if(exclusion_reason IN ('sin_vuelta_de_salida', 'salida_sin_marca')) AS stops_without_exit
  FROM pitwall.gold.fct_pit_loss
  GROUP BY session_key
),
wet AS (
  SELECT session_key, bool_or(race_is_wet) AS race_is_wet
  FROM pitwall.gold.fct_clean_laps
  GROUP BY session_key
)
SELECT
  r.session_key,
  r.season,
  r.circuit_key,
  r.circuit_short_name,
  coalesce(d.drivers, 0) AS drivers,
  coalesce(lc.drivers_with_laps, 0) AS drivers_with_laps,
  coalesce(lc.laps_rows, 0) AS laps_rows,
  coalesce(lc.laps_missing, 0) AS laps_missing,
  CASE WHEN coalesce(lc.drivers_with_laps, 0) = 0 THEN 'sin_vueltas'
       WHEN coalesce(lc.laps_missing, 0) > 0 THEN 'con_huecos'
       ELSE 'completa' END AS laps_status,
  coalesce(s.pit_rows, 0) AS pit_rows,
  coalesce(e.out_laps, 0) AS out_laps,
  coalesce(e.out_laps_without_pit, 0) AS out_laps_without_pit,
  CASE WHEN coalesce(s.pit_rows, 0) = 0 AND coalesce(e.out_laps, 0) = 0 THEN 'sin_datos'
       WHEN coalesce(s.pit_rows, 0) = 0 THEN 'sin_pit'
       WHEN coalesce(e.out_laps_without_pit, 0) > 0 THEN 'parcial'
       ELSE 'completa' END AS pit_status,
  coalesce(s.pit_rows_exit_marked, 0) AS pit_rows_exit_marked,
  coalesce(s.stops_without_exit, 0) AS stops_without_exit,
  coalesce(s.stops_valid, 0) AS stops_valid,
  coalesce(s.stops_red, 0) AS stops_red,
  coalesce(s.stops_neutralized, 0) AS stops_neutralized,
  coalesce(s.stops_lane_over_60s, 0) AS stops_lane_over_60s,
  coalesce(s.stops_consecutive, 0) AS stops_consecutive,
  coalesce(s.stops_without_tyre_change, 0) AS stops_without_tyre_change,
  coalesce(w.race_is_wet, false) AS race_is_wet,
  coalesce(s.stops_main, 0) AS stops_main
FROM races r
LEFT JOIN drivers d ON d.session_key = r.session_key
LEFT JOIN laps_cov lc ON lc.session_key = r.session_key
LEFT JOIN exits e ON e.session_key = r.session_key
LEFT JOIN stops s ON s.session_key = r.session_key
LEFT JOIN wet w ON w.session_key = r.session_key;
