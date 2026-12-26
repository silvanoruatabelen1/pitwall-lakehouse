# minimo_perdida

Corrida el 2026-12-23 23:03 UTC.

| season | circuit_short_name | driver_number | lap_number | pit_loss_s | lane_duration | in_lap_s | out_lap_s | referencia_stint_s | ritmo_local_s | brecha_s | baseline_drift | pit_loss_con_ritmo_local_s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2025 | Monte Carlo | 63 | 53 | 10.84 | 19.4 | 87.9 | 80.8 | 78.94 | 76.28 | 2.66 | true | 16.16 |
| 2025 | Monte Carlo | 55 | 48 | 13.31 | 24.498 | 92.9 | 79.0 | 79.27 | 75.4 | 3.86 | true | 21.03 |
| 2025 | Monte Carlo | 22 | 73 | 13.62 | 24.086 | 91.9 | 79.5 | 78.89 | 75.61 | 3.28 | true | 20.18 |
| 2024 | Monte Carlo | 1 | 52 | 15.53 | 23.8 | 93.9 | 78.7 | 78.55 | 76.98 | 1.57 | false | 18.67 |
| 2025 | Monte Carlo | 12 | 69 | 15.69 | 24.457 | 94.1 | 79.5 | 78.97 | 75.29 | 3.68 | true | 23.05 |
| 2024 | Baku | 4 | 37 | 15.73 | 19.7 | 111.0 | 122.5 | 108.9 | 106.81 | 2.09 | true | 19.92 |
| 2024 | Monte Carlo | 2 | 57 | 15.85 | 24.3 | 97.7 | 79.8 | 80.85 | 77.97 | 2.88 | true | 21.62 |
| 2025 | Zandvoort | 12 | 51 | 16.15 | 17.365 | 77.2 | 89.1 | 75.05 | 75.05 | 0.0 | false | 16.15 |

## SQL

```sql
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
```
