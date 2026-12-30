-- P1 (S7): las paradas de la muestra principal, que es toda la entrada del cálculo.
-- Las medianas, los intervalos y la replicabilidad salen de `src/pitwall/p1.py` sobre estas filas:
-- `cluster_median_ci` para la cifra global (remuestrea carreras), `median_ci` para cada circuito y
-- temporada (remuestrea paradas dentro de esa carrera), `replicability` e `is_fragile`.
-- Semilla 20260730 y 2000 repeticiones: con la misma entrada, los mismos intervalos.
-- Resultado en `evidence/s7/p1.md`. Sólo lectura: no escribe ninguna tabla.
SELECT
  season,
  circuit_key,
  circuit_short_name,
  session_key,
  pit_loss_s,
  local_pace_s,       -- referencia alternativa para la sensibilidad (criterio P1-4)
  in_lap_duration,
  out_lap_duration,
  lane_duration       -- el tiempo en el carril, que NO es la pérdida (criterio P1-5)
FROM pitwall.gold.fct_pit_loss
WHERE in_main_figure
