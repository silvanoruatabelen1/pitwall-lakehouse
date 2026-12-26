-- Degradación por compuesto x circuito x temporada (P2, CA-04).
--
-- Pendiente = cuántos segundos más lenta se vuelve una vuelta por cada vuelta de edad del neumático,
-- DENTRO de un mismo stint: tanto la duración como la edad se centran en la media de su stint
-- (piloto, sesión, stint) y sobre eso se calcula `regr_slope`. Así se descuenta el ritmo propio del
-- piloto y del auto. Sin centrar, la pendiente agrupada de MEDIUM salía -0,14 s/vuelta (-0,02
-- centrada): las vueltas de más edad son de stints largos, de la parte final de la carrera, con
-- menos combustible y la pista más rápida. Ver ADR-005.
--
-- Corrección por combustible: la duración corregida suma `fuel_effect_s_per_lap` por cada vuelta
-- de carrera (lo que se ganó por quemar combustible), como si el auto fuera siempre con el tanque
-- de la salida. El valor vive únicamente en `model_params` (y en ese estado vale 0: SUPUESTO,
-- ver ADR-005). Se publican las dos pendientes, `slope_s_per_lap` (sin corregir) y
-- `slope_fuel_corrected_s_per_lap`. Dentro de un stint vuelta de carrera y edad avanzan juntas,
-- así que la corregida es la sin corregir más el parámetro.
--
-- Muestra: vueltas de `fct_clean_laps` con SOFT, MEDIUM o HARD en carreras secas
-- (INTERMEDIATE, WET y carreras mojadas quedan fuera: su degradación depende de cómo se seca la
-- pista y no es comparable con la de los lisos).
-- Dispersión: `residual_stddev_s` (desvío de las vueltas alrededor de la recta de su stint) y
-- `slope_stderr_s_per_lap` (error estándar de la pendiente). Con pocas vueltas o pocos stints
-- la pendiente es débil: `n_laps` y `n_stints` están para juzgarlo.
CREATE OR REPLACE TABLE pitwall.gold.agg_degradation AS
WITH p AS (
  SELECT
    max(CASE WHEN name = 'fuel_effect_s_per_lap' THEN value END) AS fuel_s_per_lap,
    max(CASE WHEN name = 'degradation_min_laps' THEN value END) AS min_laps,
    max(CASE WHEN name = 'degradation_min_stints' THEN value END) AS min_stints
  FROM pitwall.gold.model_params
),
laps AS (
  SELECT
    c.*,
    c.lap_duration + p.fuel_s_per_lap * c.lap_number AS lap_duration_corrected,
    concat_ws('-', c.session_key, c.driver_number, c.stint_number) AS stint_id
  FROM pitwall.gold.fct_clean_laps c
  CROSS JOIN p
  WHERE c.compound IN ('SOFT', 'MEDIUM', 'HARD') AND NOT c.race_is_wet
),
centered AS (
  SELECT
    *,
    tyre_age - avg(tyre_age) OVER w AS age_c,
    lap_duration - avg(lap_duration) OVER w AS duration_c,
    lap_duration_corrected - avg(lap_duration_corrected) OVER w AS duration_corrected_c
  FROM laps
  WINDOW w AS (PARTITION BY stint_id)
),
fit AS (
  SELECT
    compound,
    circuit_key,
    min(circuit_short_name) AS circuit_short_name,
    season,
    count(*) AS n_laps,
    count(DISTINCT stint_id) AS n_stints,
    count(DISTINCT session_key, driver_number) AS n_drivers,
    min(tyre_age) AS tyre_age_min,
    max(tyre_age) AS tyre_age_max,
    regr_slope(duration_c, age_c) AS slope_s_per_lap,
    regr_slope(duration_corrected_c, age_c) AS slope_fuel_corrected_s_per_lap,
    regr_sxx(duration_c, age_c) AS sxx,
    regr_sxy(duration_c, age_c) AS sxy,
    regr_syy(duration_c, age_c) AS syy,
    stddev_samp(lap_duration) AS lap_duration_stddev_s,
    max(min_laps) AS min_laps,
    max(min_stints) AS min_stints
  FROM centered
  CROSS JOIN p
  GROUP BY compound, circuit_key, season
)
SELECT
  compound,
  circuit_key,
  circuit_short_name,
  season,
  n_laps,
  n_stints,
  n_drivers,
  tyre_age_min,
  tyre_age_max,
  slope_s_per_lap,
  slope_fuel_corrected_s_per_lap,
  -- Grados de libertad: n vueltas menos un promedio por stint menos la pendiente. `greatest(.., 0)`:
  -- con un ajuste casi perfecto el redondeo deja la suma de residuos en -1e-14 y `sqrt` daría NaN.
  CASE WHEN n_laps - n_stints - 1 > 0 AND sxx > 0
       THEN sqrt(greatest(syy - slope_s_per_lap * sxy, 0.0D) / (n_laps - n_stints - 1) / sxx)
  END AS slope_stderr_s_per_lap,
  CASE WHEN n_laps - n_stints - 1 > 0
       THEN sqrt(greatest(syy - slope_s_per_lap * sxy, 0.0D) / (n_laps - n_stints - 1))
  END AS residual_stddev_s,
  lap_duration_stddev_s,
  n_laps >= min_laps AND n_stints >= min_stints AS is_reliable
FROM fit;
