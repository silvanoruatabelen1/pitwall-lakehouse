-- La cifra principal de P1 por circuito: mediana de la pérdida en boxes de las paradas de la
-- muestra principal (`fct_pit_loss.in_main_figure`: pista verde, carrera seca, cambio de stint,
-- no consecutiva, de 60 s o menos). La mediana y no la media: unas pocas paradas con una vuelta
-- de entrada o salida lenta por un incidente (pérdidas de 60 a 110 s) mueven la media varios
-- segundos y no mueven la mediana.
-- Se mide con las paradas en pista verde porque bajo auto de seguridad o virtual la vuelta de
-- entrada y la de salida son lentas para todos y la "pérdida" frente a la referencia deja de
-- medir el carril de boxes.
-- `n_stops_*` y `n_races_*` dicen cuánto de cada circuito entró: la cifra de un circuito con pocas
-- paradas o una sola carrera es débil y se ve acá mismo.
-- Sólo las temporadas de `model_params` (`pit_loss_first_season` a `pit_loss_last_season`): una
-- temporada cargada después no se mezcla con la cifra ya publicada sin que alguien lo decida.
-- Un circuito sin carreras en ese rango no tiene fila.
CREATE OR REPLACE TABLE pitwall.gold.agg_pit_loss AS
WITH p AS (
  SELECT
    max(CASE WHEN name = 'pit_loss_first_season' THEN value END) AS first_season,
    max(CASE WHEN name = 'pit_loss_last_season' THEN value END) AS last_season
  FROM pitwall.gold.model_params
)
SELECT
  circuit_key,
  min(circuit_short_name) AS circuit_short_name,
  count(DISTINCT session_key) AS n_races_total,
  count(*) AS n_stops_total,
  count(DISTINCT CASE WHEN in_main_figure THEN session_key END) AS n_races_main,
  count_if(in_main_figure) AS n_stops_main,
  count_if(is_valid AND under_neutralization) AS n_stops_neutralized,
  count_if(under_red) AS n_stops_red,
  count_if(is_valid AND race_is_wet AND NOT under_neutralization) AS n_stops_wet_race,
  median(CASE WHEN in_main_figure THEN pit_loss_s END) AS pit_loss_median_s,
  percentile_approx(CASE WHEN in_main_figure THEN pit_loss_s END, 0.25) AS pit_loss_p25_s,
  percentile_approx(CASE WHEN in_main_figure THEN pit_loss_s END, 0.75) AS pit_loss_p75_s,
  avg(CASE WHEN in_main_figure THEN pit_loss_s END) AS pit_loss_mean_s,
  stddev_samp(CASE WHEN in_main_figure THEN pit_loss_s END) AS pit_loss_stddev_s,
  median(CASE WHEN in_main_figure THEN lane_duration END) AS lane_duration_median_s
FROM pitwall.gold.fct_pit_loss
CROSS JOIN p
WHERE season BETWEEN p.first_season AND p.last_season
GROUP BY circuit_key;
