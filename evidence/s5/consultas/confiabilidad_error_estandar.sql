-- Qué tan firme es la pendiente de las celdas confiables: error estándar mediano y cuántas tienen
-- una pendiente que no se distingue de cero (|pendiente| < 2 x error estándar).
SELECT compound, count_if(is_reliable) AS confiables,
       round(median(CASE WHEN is_reliable THEN slope_stderr_s_per_lap END), 4) AS error_estandar_p50,
       count_if(is_reliable AND abs(slope_s_per_lap) < 2 * slope_stderr_s_per_lap)
         AS no_distinguibles_de_cero
FROM pitwall.gold.agg_degradation
GROUP BY compound ORDER BY compound
