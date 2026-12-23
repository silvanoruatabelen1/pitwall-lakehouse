# brecha_ritmo_local

Corrida el 2026-12-23 23:03 UTC.

| paradas_con_ritmo_local | brecha_p05_s | brecha_p50_s | brecha_p95_s | marcadas | mediana_actual_s | mediana_sin_marcadas_s | mediana_con_ritmo_local_s |
|---|---|---|---|---|---|---|---|
| 1011 | -0.98 | -0.07 | 1.04 | 9 | 22.61 | 22.62 | 22.38 |

## SQL

```sql
-- Brecha entre la referencia del stint y el ritmo local de las vueltas limpias que rodean la
-- parada, en la muestra principal; y qué pasaría con la mediana si se usara el ritmo local o se
-- sacaran las paradas marcadas (`baseline_drift`).
SELECT
  count(*) AS paradas_con_ritmo_local,
  round(percentile(baseline_gap_s, 0.05), 2) AS brecha_p05_s,
  round(percentile(baseline_gap_s, 0.50), 2) AS brecha_p50_s,
  round(percentile(baseline_gap_s, 0.95), 2) AS brecha_p95_s,
  count_if(baseline_drift) AS marcadas,
  round(median(pit_loss_s), 2) AS mediana_actual_s,
  round(median(CASE WHEN NOT baseline_drift THEN pit_loss_s END), 2) AS mediana_sin_marcadas_s,
  round(median(in_lap_duration + out_lap_duration - 2 * local_pace_s), 2) AS mediana_con_ritmo_local_s
FROM pitwall.gold.fct_pit_loss
WHERE in_main_figure AND local_pace_s IS NOT NULL
```
