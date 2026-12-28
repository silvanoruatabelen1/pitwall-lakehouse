-- Un circuito. circuit_key y circuit_short_name son 1:1 en 2024 y 2025 (Paso 0 de S5, sección 7);
-- si dejaran de serlo, min() elegiría un nombre de forma determinista y la verificación lo avisa.
CREATE OR REPLACE TABLE pitwall.gold.dim_circuit AS
WITH races AS (
  SELECT session_key, meeting_key, year, circuit_key, circuit_short_name
  FROM pitwall.silver.sessions
  -- Sólo carreras que ya terminaron: OpenF1 publica el calendario del año siguiente y esas
  -- sesiones llegan al catálogo sin vueltas ni paradas.
  WHERE session_name = 'Race' AND NOT coalesce(is_cancelled, false)
    AND date_end <= current_timestamp()
)
SELECT
  r.circuit_key,
  min(r.circuit_short_name) AS circuit_short_name,
  min(m.circuit_type) AS circuit_type,
  min(m.country_name) AS country_name,
  min(m.location) AS location,
  count(DISTINCT r.session_key) AS races,
  count(DISTINCT r.year) AS seasons,
  min(r.year) AS first_season,
  max(r.year) AS last_season
FROM races r
LEFT JOIN pitwall.silver.meetings m ON m.meeting_key = r.meeting_key
GROUP BY r.circuit_key;
