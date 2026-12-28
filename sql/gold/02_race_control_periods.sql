-- Períodos de neutralización de cada carrera, clasificados por MENSAJE y no por `category`
-- (contrato de datos H10; reglas medidas en el Paso 0 de S5).
--
--   SAFETY_CAR          desde SAFETY CAR DEPLOYED hasta SAFETY CAR IN THIS LAP, una roja o el final
--   VIRTUAL_SAFETY_CAR  desde (VIRTUAL SAFETY CAR|VSC) DEPLOYED hasta (…) ENDING, un auto de
--                       seguridad (que lo reemplaza), una roja o el final
--   RED_FLAG            desde RED FLAG o SESSION ABORTED hasta SESSION STARTED o el final
--   SC_RESTART          desde el último SESSION STARTED hasta ROLLING START: arranque o relanzamiento
--                       detrás del auto de seguridad, que no trae ningún mensaje de category
--                       SafetyCar (Spa 2025, vueltas 1 a 3; Interlagos 2024 tras la roja)
--
-- Una roja cierra un auto de seguridad o virtual abierto: la carrera queda detenida y el
-- relanzamiento es otro período. El final es el primer CHEQUERED FLAG o SESSION FINISHED; lo que
-- llega después no se mira. `closed_explicitly` es falso si el período terminó por otra razón que
-- su propio mensaje de cierre (p. ej. la carrera terminó bajo auto de seguridad).
-- Las vueltas se asignan por FECHA (el lap_number de un mensaje es el del líder, no el de cada
-- piloto). El final de un auto de seguridad es el mensaje `IN THIS LAP`, no el momento en que se va
-- de la pista: la vuelta que sigue cae como vuelta de relanzamiento en `fct_clean_laps`.
-- `SAFETY CAR THROUGH THE PIT LANE` (2 casos en 2024-2025) no abre ni cierra nada.
CREATE OR REPLACE TABLE pitwall.gold.race_control_periods AS
WITH races AS (
  SELECT session_key, date_end
  FROM pitwall.silver.sessions
  -- Sólo carreras que ya terminaron: OpenF1 publica el calendario del año siguiente y esas
  -- sesiones llegan al catálogo sin vueltas ni paradas.
  WHERE session_name = 'Race' AND NOT coalesce(is_cancelled, false)
    AND date_end <= current_timestamp()
),
classified AS (
  SELECT
    c.session_key,
    c.date,
    CASE
      WHEN upper(trim(c.message)) RLIKE '^(VIRTUAL SAFETY CAR|VSC) DEPLOYED' THEN 'VSC_DEPLOYED'
      WHEN upper(trim(c.message)) RLIKE '^(VIRTUAL SAFETY CAR|VSC) ENDING' THEN 'VSC_ENDING'
      WHEN upper(trim(c.message)) RLIKE '^SAFETY CAR DEPLOYED' THEN 'SC_DEPLOYED'
      WHEN upper(trim(c.message)) RLIKE '^SAFETY CAR IN THIS LAP' THEN 'SC_IN_THIS_LAP'
      WHEN upper(trim(c.message)) = 'SESSION ABORTED'
        OR (c.category = 'Flag' AND c.flag = 'RED') THEN 'RED'
      WHEN upper(trim(c.message)) = 'SESSION STARTED' THEN 'SESSION_STARTED'
      WHEN upper(trim(c.message)) = 'ROLLING START' THEN 'ROLLING_START'
      WHEN upper(trim(c.message)) IN ('SESSION FINISHED', 'CHEQUERED FLAG') THEN 'FINISH'
    END AS kind
  FROM pitwall.silver.race_control c
  JOIN races r ON r.session_key = c.session_key
),
finish AS (
  SELECT
    r.session_key,
    coalesce(min(CASE WHEN e.kind = 'FINISH' THEN e.date END), r.date_end, max(e.date)) AS finish_ts
  FROM races r
  LEFT JOIN classified e ON e.session_key = r.session_key
  GROUP BY r.session_key, r.date_end
),
events AS (
  SELECT e.session_key, e.date, e.kind
  FROM classified e
  JOIN finish f ON f.session_key = e.session_key
  WHERE e.kind IS NOT NULL AND e.date <= f.finish_ts
),
sc AS (
  SELECT s.session_key, 'SAFETY_CAR' AS period_type, s.date AS start_ts,
         min(e.date) AS end_ts, min_by(e.kind, e.date) AS closed_by
  FROM events s
  LEFT JOIN events e ON e.session_key = s.session_key AND e.date > s.date
    AND e.kind IN ('SC_IN_THIS_LAP', 'RED', 'FINISH')
  WHERE s.kind = 'SC_DEPLOYED'
  GROUP BY s.session_key, s.date
),
vsc AS (
  SELECT s.session_key, 'VIRTUAL_SAFETY_CAR' AS period_type, s.date AS start_ts,
         min(e.date) AS end_ts, min_by(e.kind, e.date) AS closed_by
  FROM events s
  LEFT JOIN events e ON e.session_key = s.session_key AND e.date > s.date
    AND e.kind IN ('VSC_ENDING', 'SC_DEPLOYED', 'RED', 'FINISH')
  WHERE s.kind = 'VSC_DEPLOYED'
  GROUP BY s.session_key, s.date
),
red AS (
  SELECT s.session_key, 'RED_FLAG' AS period_type, s.date AS start_ts,
         min(e.date) AS end_ts, min_by(e.kind, e.date) AS closed_by
  FROM events s
  LEFT JOIN events e ON e.session_key = s.session_key AND e.date > s.date
    AND e.kind IN ('SESSION_STARTED', 'FINISH')
  WHERE s.kind = 'RED'
  GROUP BY s.session_key, s.date
),
restart AS (
  SELECT e.session_key, 'SC_RESTART' AS period_type, max(s.date) AS start_ts,
         e.date AS end_ts, 'ROLLING_START' AS closed_by
  FROM events e
  JOIN events s ON s.session_key = e.session_key AND s.kind = 'SESSION_STARTED' AND s.date < e.date
  WHERE e.kind = 'ROLLING_START'
  GROUP BY e.session_key, e.date
),
unioned AS (
  SELECT * FROM sc
  UNION ALL SELECT * FROM vsc
  UNION ALL SELECT * FROM red
  UNION ALL SELECT * FROM restart
),
-- RED FLAG y SESSION ABORTED llegan con segundos de diferencia y cierran en el mismo instante:
-- son un solo período, el que empieza antes.
merged AS (
  SELECT u.session_key, u.period_type, min(u.start_ts) AS start_ts,
         coalesce(u.end_ts, f.finish_ts) AS end_ts,
         coalesce(min(u.closed_by), 'FINISH') AS closed_by
  FROM unioned u
  JOIN finish f ON f.session_key = u.session_key
  GROUP BY u.session_key, u.period_type, coalesce(u.end_ts, f.finish_ts)
)
SELECT
  session_key,
  period_type,
  start_ts,
  end_ts,
  closed_by,
  (period_type = 'SAFETY_CAR' AND closed_by = 'SC_IN_THIS_LAP')
    OR (period_type = 'VIRTUAL_SAFETY_CAR' AND closed_by = 'VSC_ENDING')
    OR (period_type = 'RED_FLAG' AND closed_by = 'SESSION_STARTED')
    OR (period_type = 'SC_RESTART' AND closed_by = 'ROLLING_START') AS closed_explicitly,
  (unix_micros(end_ts) - unix_micros(start_ts)) / 1e6 AS duration_s
FROM merged;
