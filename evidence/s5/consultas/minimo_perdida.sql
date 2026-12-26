-- Las 8 paradas de menor pérdida de la muestra principal (`fct_pit_loss.in_main_figure`), con la
-- pérdida que daría el ritmo local en lugar de la referencia del stint.
SELECT season, circuit_short_name, driver_number, lap_number,
       round(pit_loss_s, 2) AS pit_loss_s,
       lane_duration,
       round(in_lap_duration, 1) AS in_lap_s,
       round(out_lap_duration, 1) AS out_lap_s,
       round(baseline_lap_duration, 2) AS referencia_stint_s,
       round(local_pace_s, 2) AS ritmo_local_s,
       round(baseline_gap_s, 2) AS brecha_s,
       baseline_drift,
       round(in_lap_duration + out_lap_duration - 2 * local_pace_s, 2) AS pit_loss_con_ritmo_local_s
FROM pitwall.gold.fct_pit_loss
WHERE in_main_figure
ORDER BY pit_loss_s
LIMIT 8
