-- Una vuelta limpia (P2). Una vuelta es limpia si:
--   · tiene duración plausible (DQ-03: model_params) y `date_start`;
--   · no es la vuelta 1 (salida parada: 56 sin duración y 33 sin `date_start` en 2024-2025, y
--     una duración distinta a la de ritmo de carrera);
--   · no es de salida de boxes (`is_pit_out_lap`) ni de entrada: hay una fila de `pit` en esa vuelta
--     (sea o no un cambio de neumáticos) o la vuelta siguiente es de salida y no hay fila de `pit` en
--     ninguna de las dos (una carrera sin cobertura de `pit`; en 2024-2025 no ocurre);
--   · no se solapa en el tiempo con un período de auto de seguridad, virtual, relanzamiento
--     detrás del auto de seguridad ni bandera roja (`race_control_periods`, por fecha);
--   · no es la vuelta de relanzamiento: la primera vuelta de cada piloto que empieza después de
--     que terminó un auto de seguridad, un relanzamiento o una roja. Medido en carreras secas
--     (`evidence/s5/consultas/relanzamiento.sql`): esa vuelta sale ~1,9 % más lenta que la mediana
--     del stint (p50 1,019; p25-p75 1,008-1,040), la segunda ~0,6 % (1,006) y la tercera ~0,2 %
--     (1,002). Sólo se descarta la primera; la segunda queda adentro con ese sesgo chico. Tras un
--     virtual no hay efecto (p50 1,000), así que no se descarta;
--   · la cubre exactamente un stint con compuesto conocido (así se calcula la edad).
-- La vuelta de entrada, además de ser excluida, hace que la anterior a una salida sin fila de `pit`
-- no sea limpia: sin eso una carrera sin cobertura de `pit` dejaría vueltas de +20 s como limpias.
-- Las vueltas con lluvia o con INTERMEDIATE/WET NO se descartan acá: se marcan (`rainfall`,
-- `is_wet_compound`, `race_is_wet`) y `agg_degradation` decide qué hace con ellas.
-- Edad del neumático al inicio de la vuelta = tyre_age_at_start + vuelta - lap_start.
CREATE OR REPLACE TABLE pitwall.gold.fct_clean_laps AS
WITH p AS (
  SELECT
    max(CASE WHEN name = 'lap_duration_min_s' THEN value END) AS min_s,
    max(CASE WHEN name = 'lap_duration_max_s' THEN value END) AS max_s,
    max(CASE WHEN name = 'wet_rain_laps_share' THEN value END) AS wet_share
  FROM pitwall.gold.model_params
),
races AS (
  SELECT session_key, year AS season, circuit_key, circuit_short_name
  FROM pitwall.silver.sessions
  -- Sólo carreras que ya terminaron: OpenF1 publica el calendario del año siguiente y esas
  -- sesiones llegan al catálogo sin vueltas ni paradas.
  WHERE session_name = 'Race' AND NOT coalesce(is_cancelled, false)
    AND date_end <= current_timestamp()
),
laps AS (
  SELECT
    l.session_key, l.driver_number, l.lap_number, l.date_start, l.lap_duration,
    l.is_pit_out_lap,
    r.season, r.circuit_key, r.circuit_short_name,
    CASE WHEN l.date_start IS NOT NULL AND l.lap_duration IS NOT NULL
         THEN timestamp_micros(unix_micros(l.date_start) + CAST(round(l.lap_duration * 1e6) AS BIGINT))
    END AS end_ts
  FROM pitwall.silver.laps l
  JOIN races r ON r.session_key = l.session_key
),
in_laps AS (
  SELECT session_key, driver_number, lap_number FROM pitwall.silver.pit_stops
  UNION
  SELECT o.session_key, o.driver_number, o.lap_number - 1
  FROM pitwall.silver.laps o
  WHERE o.is_pit_out_lap AND o.lap_number >= 2
    AND NOT EXISTS (
      SELECT 1 FROM pitwall.silver.pit_stops q
      WHERE q.session_key = o.session_key AND q.driver_number = o.driver_number
        AND (q.lap_number = o.lap_number - 1 OR q.lap_number = o.lap_number)
    )
),
neutral AS (
  SELECT l.session_key, l.driver_number, l.lap_number, true AS is_neutralized
  FROM laps l
  JOIN pitwall.gold.race_control_periods d
    ON d.session_key = l.session_key AND d.start_ts < l.end_ts AND d.end_ts > l.date_start
  GROUP BY l.session_key, l.driver_number, l.lap_number
),
-- La primera vuelta de cada piloto que arranca en el instante en que termina el período, o después.
relaunch AS (
  SELECT session_key, driver_number, lap_number, true AS is_relaunch
  FROM (
    SELECT l.session_key, l.driver_number, l.lap_number,
           row_number() OVER (PARTITION BY d.session_key, d.period_type, d.start_ts, l.driver_number
                              ORDER BY l.date_start) AS k
    FROM laps l
    JOIN pitwall.gold.race_control_periods d
      ON d.session_key = l.session_key AND l.date_start >= d.end_ts
    WHERE d.period_type IN ('SAFETY_CAR', 'SC_RESTART', 'RED_FLAG')
  )
  WHERE k = 1
  GROUP BY session_key, driver_number, lap_number
),
rain AS (
  SELECT l.session_key, l.driver_number, l.lap_number, max_by(w.rainfall, w.date) AS rainfall
  FROM laps l
  JOIN pitwall.silver.weather w ON w.session_key = l.session_key AND w.date <= l.date_start
  GROUP BY l.session_key, l.driver_number, l.lap_number
),
with_stint AS (
  SELECT
    l.*,
    s.stint_number, s.compound, s.lap_start, s.tyre_age_at_start,
    count(s.stint_number) OVER (PARTITION BY l.session_key, l.driver_number, l.lap_number)
      AS stints_covering,
    coalesce(i.lap_number IS NOT NULL, false) AS is_in_lap,
    coalesce(n.is_neutralized, false) AS is_neutralized,
    coalesce(x.is_relaunch, false) AS is_relaunch,
    coalesce(r.rainfall, false) AS rainfall
  FROM laps l
  LEFT JOIN pitwall.silver.stints s
    ON s.session_key = l.session_key AND s.driver_number = l.driver_number
   AND l.lap_number BETWEEN s.lap_start AND s.lap_end
  LEFT JOIN in_laps i
    ON i.session_key = l.session_key AND i.driver_number = l.driver_number
   AND i.lap_number = l.lap_number
  LEFT JOIN neutral n
    ON n.session_key = l.session_key AND n.driver_number = l.driver_number
   AND n.lap_number = l.lap_number
  LEFT JOIN relaunch x
    ON x.session_key = l.session_key AND x.driver_number = l.driver_number
   AND x.lap_number = l.lap_number
  LEFT JOIN rain r
    ON r.session_key = l.session_key AND r.driver_number = l.driver_number
   AND r.lap_number = l.lap_number
),
-- Carrera mojada: alguna vuelta con INTERMEDIATE o WET, o al menos `wet_rain_laps_share` de sus
-- vueltas con lluvia al inicio. `rainfall` solo no alcanza en ninguno de los dos sentidos: con la
-- lluvia ya terminada la pista sigue mojada y se corre con INTERMEDIATE (Montreal 2024 e Interlagos
-- 2024, cientos de vueltas con INTERMEDIATE sin lluvia), y una sola medición con lluvia no moja una
-- carrera que se corrió con slicks (Catalunya 2024, Miami 2025).
wet_races AS (
  SELECT w.session_key
  FROM with_stint w
  CROSS JOIN p
  GROUP BY w.session_key, p.wet_share
  HAVING bool_or(w.compound IN ('INTERMEDIATE', 'WET'))
      OR avg(CASE WHEN w.rainfall THEN 1.0 ELSE 0.0 END) >= p.wet_share
)
SELECT
  w.session_key,
  w.driver_number,
  w.lap_number,
  w.season,
  w.circuit_key,
  w.circuit_short_name,
  w.stint_number,
  w.compound,
  w.tyre_age_at_start + w.lap_number - w.lap_start AS tyre_age,
  w.lap_duration,
  w.date_start,
  w.rainfall,
  w.compound IN ('INTERMEDIATE', 'WET') AS is_wet_compound,
  (wr.session_key IS NOT NULL) AS race_is_wet
FROM with_stint w
CROSS JOIN p
LEFT JOIN wet_races wr ON wr.session_key = w.session_key
WHERE w.lap_number > 1
  AND w.date_start IS NOT NULL
  AND w.lap_duration BETWEEN p.min_s AND p.max_s
  AND NOT coalesce(w.is_pit_out_lap, false)
  AND NOT w.is_in_lap
  AND NOT w.is_neutralized
  AND NOT w.is_relaunch
  AND w.stints_covering = 1
  AND w.compound IN ('SOFT', 'MEDIUM', 'HARD', 'INTERMEDIATE', 'WET');
