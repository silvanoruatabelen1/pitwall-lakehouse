-- Un paso por el carril de boxes (una fila de `pit_stops`). Responde P1.
--
--   pérdida = vuelta de entrada (L) + vuelta de salida (L+1) - 2 x mediana de las vueltas limpias
--             del piloto en los stints adyacentes (el que cubre L-1 y el que cubre L+2, abajo)
--   La mediana es una sola para los dos stints. Medido sobre la muestra principal, restar la mediana
--   de cada stint por separado (in + out - antes - después) mueve la mediana de 22,60 a 22,67 s y
--   cada parada 0,5 s (p95 1,8 s): `evidence/s5/verificacion.md`.
--
-- · Entrada = L. Contraste del Paso 0 (1580 de 1585): `pit.date` es el instante de SALIDA del
--   carril, y `pit.date - lane_duration` cae dentro de L.
-- · Salida = L+1 sólo si tiene `is_pit_out_lap`. Si no, el paso se excluye y se cuenta.
-- · `pit_loss_s` sólo tiene valor si el paso no se excluye; los motivos están en `exclusion_reason`
--   (el primero que corresponde, en este orden) y cada condición también es una columna aparte.
-- · La vuelta de entrada y la de salida se miran como una ventana [inicio de L, fin de L+1]: si se
--   solapa con una bandera roja el paso se excluye; con un auto de seguridad, virtual o
--   relanzamiento detrás del auto de seguridad, el paso se conserva y `track_status` lo dice.
-- · `lane_over_60s` marca los pasos de más de 60 s (se conservan salvo que estén bajo roja).
-- · `is_consecutive`: el piloto tiene otra fila de `pit` en L-1 o L+1: la vuelta de salida de una
--   es la de entrada de la otra y la fórmula no vale; se excluyen de la cifra principal.
-- · Stints adyacentes: el que cubre L-1 y el que cubre L+2, no los que cubren L y L+1. El límite
--   entre dos stints no cae siempre en el mismo lugar: en la mayoría de las paradas el stint
--   termina en L y el siguiente empieza en L+1, pero en otras (Mónaco 2025, Melbourne 2024,
--   Montreal 2025) el siguiente empieza en L. Mirando L-1 y L+2 el resultado no depende de eso.
-- · `has_tyre_change`: el stint de L-1 y el de L+2 son distintos. Sin cambio de stint el paso es
--   una sanción, una reparación o un paso bajo auto de seguridad, no una parada típica.
-- · `race_is_wet`: la carrera tuvo INTERMEDIATE, WET o lluvia (fct_clean_laps). Con pista mojada o
--   secándose la referencia mezcla neumáticos y ritmos: en Spa 2025 y Silverstone la pérdida
--   medida pasaba de 45 s con 23 s de carril.
-- · `baseline_drift`: la referencia difiere en más de `baseline_drift_max_s` del ritmo local
--   (`local_pace_s`). Sólo marca; el motivo está en el comentario de `local_pace`. Un paso marcado
--   tiene la pérdida sesgada en unas 2 x la brecha (Mónaco 2025, Russell, vuelta 53: 10,8 s con la
--   referencia del stint y 16,2 s con el ritmo local).
-- · `neutralization_window` y `neutralization_at_entry` (S7): qué tipo de neutralización, no sólo si
--   la hubo. La primera mira toda la ventana [inicio de L, fin de L+1] y por eso una parada puede
--   tocar dos regímenes; se resuelve con el más restrictivo (roja > auto de seguridad > virtual >
--   relanzamiento). La segunda mira el régimen en el instante de entrada al carril
--   (`pit.date - lane_duration`), que es uno solo y es el que usa P4: lo que pasaba cuando el piloto
--   decidió parar, no lo que pasó después. Ninguna de las dos entra en `in_main_figure`.
-- · `in_main_figure`: pérdida calculable, pista verde, carrera seca, no consecutivo, con cambio de
--   stint y de 60 s o menos. Es la muestra de `agg_pit_loss`. **No cambia con S7.**
CREATE OR REPLACE TABLE pitwall.gold.fct_pit_loss AS
WITH p AS (
  SELECT
    max(CASE WHEN name = 'lane_duration_long_s' THEN value END) AS long_s,
    max(CASE WHEN name = 'min_baseline_laps' THEN value END) AS min_baseline,
    max(CASE WHEN name = 'baseline_drift_max_s' THEN value END) AS drift_max_s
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
stops AS (
  SELECT
    s.session_key, s.driver_number, s.lap_number, s.date AS pit_date, s.lane_duration,
    r.season, r.circuit_key, r.circuit_short_name
  FROM pitwall.silver.pit_stops s
  JOIN races r ON r.session_key = s.session_key
),
laps AS (
  SELECT
    t.*,
    l0.lap_number IS NOT NULL AS in_lap_exists,
    l0.lap_duration AS in_lap_duration,
    l0.date_start AS in_lap_start,
    l1.lap_number IS NOT NULL AS exit_lap_exists,
    coalesce(l1.is_pit_out_lap, false) AS exit_lap_marked,
    l1.lap_duration AS out_lap_duration,
    -- `pit.date - lane_duration` es la entrada estimada: 45 de 1646 pasos de 2024-2025 caen fuera de L
    coalesce(
      timestamp_micros(unix_micros(t.pit_date) - CAST(round(t.lane_duration * 1e6) AS BIGINT))
        BETWEEN l0.date_start
        AND timestamp_micros(unix_micros(l0.date_start) + CAST(round(l0.lap_duration * 1e6) AS BIGINT)),
      false) AS entry_in_lap,
    l1.date_start AS out_lap_start,
    coalesce(pr.lap_number IS NOT NULL, false) OR coalesce(nx.lap_number IS NOT NULL, false)
      AS is_consecutive
  FROM stops t
  LEFT JOIN pitwall.silver.laps l0
    ON l0.session_key = t.session_key AND l0.driver_number = t.driver_number
   AND l0.lap_number = t.lap_number
  LEFT JOIN pitwall.silver.laps l1
    ON l1.session_key = t.session_key AND l1.driver_number = t.driver_number
   AND l1.lap_number = t.lap_number + 1
  LEFT JOIN pitwall.silver.pit_stops pr
    ON pr.session_key = t.session_key AND pr.driver_number = t.driver_number
   AND pr.lap_number = t.lap_number - 1
  LEFT JOIN pitwall.silver.pit_stops nx
    ON nx.session_key = t.session_key AND nx.driver_number = t.driver_number
   AND nx.lap_number = t.lap_number + 1
),
stint_before AS (
  SELECT l.session_key, l.driver_number, l.lap_number, min(s.stint_number) AS stint_before
  FROM laps l
  JOIN pitwall.silver.stints s
    ON s.session_key = l.session_key AND s.driver_number = l.driver_number
   AND l.lap_number - 1 BETWEEN s.lap_start AND s.lap_end
  GROUP BY l.session_key, l.driver_number, l.lap_number
),
stint_after AS (
  SELECT l.session_key, l.driver_number, l.lap_number, max(s.stint_number) AS stint_after
  FROM laps l
  JOIN pitwall.silver.stints s
    ON s.session_key = l.session_key AND s.driver_number = l.driver_number
   AND l.lap_number + 2 BETWEEN s.lap_start AND s.lap_end
  GROUP BY l.session_key, l.driver_number, l.lap_number
),
with_stints AS (
  SELECT l.*, b.stint_before, a.stint_after
  FROM laps l
  LEFT JOIN stint_before b
    ON b.session_key = l.session_key AND b.driver_number = l.driver_number
   AND b.lap_number = l.lap_number
  LEFT JOIN stint_after a
    ON a.session_key = l.session_key AND a.driver_number = l.driver_number
   AND a.lap_number = l.lap_number
),
wet AS (
  SELECT session_key, bool_or(race_is_wet) AS race_is_wet
  FROM pitwall.gold.fct_clean_laps
  GROUP BY session_key
),
baseline AS (
  SELECT
    w.session_key, w.driver_number, w.lap_number,
    median(c.lap_duration) AS baseline_lap_duration,
    count(*) AS n_baseline_laps
  FROM with_stints w
  JOIN pitwall.gold.fct_clean_laps c
    ON c.session_key = w.session_key AND c.driver_number = w.driver_number
   AND (c.stint_number = w.stint_before OR c.stint_number = w.stint_after)
  GROUP BY w.session_key, w.driver_number, w.lap_number
),
-- Ritmo local: mediana de las vueltas limpias de las tres vueltas anteriores a la de entrada y las
-- tres posteriores a la de salida. La referencia del stint (`baseline`) es la mediana de todo el
-- stint: si el ritmo cambia mucho dentro de él (combustible, evolución de la pista; Mónaco), la
-- referencia queda lejos del ritmo que el piloto tenía en el momento de parar.
local_pace AS (
  SELECT w.session_key, w.driver_number, w.lap_number,
         median(c.lap_duration) AS local_pace_s, count(*) AS n_local_laps
  FROM with_stints w
  JOIN pitwall.gold.fct_clean_laps c
    ON c.session_key = w.session_key AND c.driver_number = w.driver_number
   AND (c.lap_number BETWEEN w.lap_number - 3 AND w.lap_number - 1
        OR c.lap_number BETWEEN w.lap_number + 2 AND w.lap_number + 4)
  GROUP BY w.session_key, w.driver_number, w.lap_number
),
windows AS (
  SELECT
    w.session_key, w.driver_number, w.lap_number,
    least(
      w.in_lap_start,
      timestamp_micros(unix_micros(w.pit_date) - CAST(round(w.lane_duration * 1e6) AS BIGINT))
    ) AS window_start,
    greatest(
      w.pit_date,
      w.out_lap_start,
      CASE WHEN w.out_lap_start IS NOT NULL AND w.out_lap_duration IS NOT NULL
           THEN timestamp_micros(
             unix_micros(w.out_lap_start) + CAST(round(w.out_lap_duration * 1e6) AS BIGINT))
      END
    ) AS window_end
  FROM with_stints w
),
status AS (
  SELECT
    x.session_key, x.driver_number, x.lap_number,
    bool_or(d.period_type = 'RED_FLAG') AS under_red,
    bool_or(d.period_type <> 'RED_FLAG') AS under_neutralization,
    bool_or(d.period_type = 'SAFETY_CAR') AS window_safety_car,
    bool_or(d.period_type = 'VIRTUAL_SAFETY_CAR') AS window_virtual_safety_car,
    bool_or(d.period_type = 'SC_RESTART') AS window_sc_restart
  FROM windows x
  JOIN pitwall.gold.race_control_periods d
    ON d.session_key = x.session_key AND d.start_ts < x.window_end AND d.end_ts > x.window_start
  GROUP BY x.session_key, x.driver_number, x.lap_number
),
-- Régimen en el INSTANTE DE ENTRADA al carril (`pit.date - lane_duration`), que es el momento en que
-- el piloto decidió parar. `neutralization_window` mira toda la ventana de dos vueltas y por eso una
-- parada puede tocar dos regímenes; el instante de entrada es uno solo, así que no hay ambigüedad.
-- Para P4 el régimen que importa es éste: lo que estaba pasando cuando entró, no lo que pasó después.
entry_status AS (
  SELECT
    w.session_key, w.driver_number, w.lap_number,
    max_by(d.period_type, CASE d.period_type
      WHEN 'RED_FLAG' THEN 4 WHEN 'SAFETY_CAR' THEN 3
      WHEN 'SC_RESTART' THEN 2 ELSE 1 END) AS entry_period_type
  FROM with_stints w
  JOIN pitwall.gold.race_control_periods d
    ON d.session_key = w.session_key
   AND d.start_ts <= timestamp_micros(
         unix_micros(w.pit_date) - CAST(round(w.lane_duration * 1e6) AS BIGINT))
   AND d.end_ts >= timestamp_micros(
         unix_micros(w.pit_date) - CAST(round(w.lane_duration * 1e6) AS BIGINT))
  GROUP BY w.session_key, w.driver_number, w.lap_number
),
joined AS (
  SELECT
    w.*,
    b.baseline_lap_duration, coalesce(b.n_baseline_laps, 0) AS n_baseline_laps,
    CASE WHEN lp.n_local_laps >= 3 THEN lp.local_pace_s END AS local_pace_s,
    coalesce(s.under_red, false) AS under_red,
    coalesce(s.under_neutralization, false) AS under_neutralization,
    coalesce(s.window_safety_car, false) AS window_safety_car,
    coalesce(s.window_virtual_safety_car, false) AS window_virtual_safety_car,
    coalesce(s.window_sc_restart, false) AS window_sc_restart,
    coalesce(es.entry_period_type, 'GREEN') AS entry_period_type,
    coalesce(wt.race_is_wet, false) AS race_is_wet,
    coalesce(w.lane_duration > p.long_s, false) AS lane_over_60s,
    coalesce(w.stint_before IS NOT NULL AND w.stint_after IS NOT NULL
             AND w.stint_before <> w.stint_after, false) AS has_tyre_change,
    p.min_baseline, p.drift_max_s
  FROM with_stints w
  CROSS JOIN p
  LEFT JOIN baseline b
    ON b.session_key = w.session_key AND b.driver_number = w.driver_number
   AND b.lap_number = w.lap_number
  LEFT JOIN local_pace lp
    ON lp.session_key = w.session_key AND lp.driver_number = w.driver_number
   AND lp.lap_number = w.lap_number
  LEFT JOIN status s
    ON s.session_key = w.session_key AND s.driver_number = w.driver_number
   AND s.lap_number = w.lap_number
  LEFT JOIN entry_status es
    ON es.session_key = w.session_key AND es.driver_number = w.driver_number
   AND es.lap_number = w.lap_number
  LEFT JOIN wet wt ON wt.session_key = w.session_key
),
reasoned AS (
  SELECT
    j.*,
    CASE
      WHEN j.under_red THEN 'bandera_roja'
      WHEN NOT j.exit_lap_exists THEN 'sin_vuelta_de_salida'
      WHEN NOT j.exit_lap_marked THEN 'salida_sin_marca'
      WHEN NOT j.in_lap_exists OR j.in_lap_duration IS NULL THEN 'sin_duracion_de_entrada'
      WHEN j.out_lap_duration IS NULL THEN 'sin_duracion_de_salida'
      WHEN j.n_baseline_laps < j.min_baseline THEN 'referencia_insuficiente'
    END AS exclusion_reason
  FROM joined j
)
SELECT
  session_key,
  driver_number,
  lap_number,
  lap_number + 1 AS exit_lap_number,
  season,
  circuit_key,
  circuit_short_name,
  pit_date,
  lane_duration,
  in_lap_duration,
  out_lap_duration,
  baseline_lap_duration,
  n_baseline_laps,
  local_pace_s,
  baseline_lap_duration - local_pace_s AS baseline_gap_s,
  coalesce(abs(baseline_lap_duration - local_pace_s) > drift_max_s, false) AS baseline_drift,
  stint_before,
  stint_after,
  CASE WHEN exclusion_reason IS NULL
       THEN in_lap_duration + out_lap_duration - 2 * baseline_lap_duration
  END AS pit_loss_s,
  exclusion_reason,
  exclusion_reason IS NULL AS is_valid,
  exit_lap_exists,
  exit_lap_marked,
  entry_in_lap,
  under_red,
  under_neutralization,
  race_is_wet,
  CASE WHEN under_red THEN 'ROJA'
       WHEN under_neutralization THEN 'NEUTRALIZADA'
       ELSE 'VERDE' END AS track_status,
  window_safety_car,
  window_virtual_safety_car,
  window_sc_restart,
  -- Régimen de la VENTANA de dos vueltas, con el más restrictivo primero. `track_status` dice si
  -- hubo neutralización; esto dice de qué tipo. No entra en `in_main_figure`.
  CASE WHEN under_red THEN 'RED_FLAG'
       WHEN window_safety_car THEN 'SAFETY_CAR'
       WHEN window_virtual_safety_car THEN 'VIRTUAL_SAFETY_CAR'
       WHEN window_sc_restart THEN 'SC_RESTART'
       ELSE 'GREEN' END AS neutralization_window,
  -- Régimen en el INSTANTE DE ENTRADA al carril: el que usa P4.
  entry_period_type AS neutralization_at_entry,
  lane_over_60s,
  is_consecutive,
  has_tyre_change,
  (exclusion_reason IS NULL AND NOT under_neutralization AND NOT race_is_wet
   AND NOT is_consecutive AND has_tyre_change AND NOT lane_over_60s) AS in_main_figure
FROM reasoned;
