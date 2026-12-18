# Refresh elegido por el motor y fallo del umbral (S4)

Salida del registro de eventos del pipeline `pitwall_silver` (eventos `planning_information` y `update_progress`), 2026-12-18.

## Técnica de refresh por vista

| Vistas | Actualización 1 (carga inicial) | Actualización 2 (Bronze sin cambios) |
|---|---|---|
| `checked_*` (8) y `dq_extractions` | `COMPLETE_RECOMPUTE` (`FIRST_COMPUTATION`; en `checked_laps` además `INCREMENTAL_PLAN_REJECTED_BY_COST_MODEL`) | `NO_OP` |
| `<tabla>` y `<tabla>_quarantine` (16) | `COMPLETE_RECOMPUTE` (`FIRST_COMPUTATION`, `PLAN_NOT_DETERMINISTIC`) | `COMPLETE_RECOMPUTE` (`PLAN_NOT_DETERMINISTIC`) |
| `dq_pit_coverage` | `COMPLETE_RECOMPUTE` (`FIRST_COMPUTATION`) | `COMPLETE_RECOMPUTE` (`DATA_HAS_CHANGED`: sus entradas Silver se recalcularon) |

Ninguna vista se refrescó de forma incremental. La causa de `PLAN_NOT_DETERMINISTIC` en Silver y cuarentena es `_processed_at = current_timestamp()` (`src/pitwall/silver.py`, `silver_frame` y `quarantine_frame`).

## Fallo del umbral

Prueba temporal con `QUARANTINE_TOLERANCE = -1.0` (la condición `_quarantined_rows <= -1 * _total_rows` no se cumple nunca), desplegada y ejecutada con `pitwall_job`; la constante se revirtió a `0.01` y se redesplegó después.

- Job `49992745373028`: `FAILED`; `bronze` en 1 intento y `silver` en 2 (1 reintento de la tarea).
- Dos actualizaciones del pipeline (`4a1b8c…` y `7f364d…`), es decir, `numUpdateRetryAttempts: "0"` no sumó reintentos propios.
- Mensaje: `Update 4a1b8c is FAILED since flow pitwall.silver.checked_stints failed an expectation check.` Los 8 `checked_*` fallaron o se omitieron, y las tablas Silver, las de cuarentena y `dq_pit_coverage` quedaron `SKIPPED due to upstream failure(s)`.
- Silver conservó su último estado: [verificacion_umbral_fallo.md](verificacion_umbral_fallo.md) muestra los mismos conteos y 0 claves repetidas (la única línea en `FALLA` es la del estado del job).
- Corrida 3 (job `378652496007749`) con el umbral real: `SUCCESS` y conteos iguales a los de la corrida 1 ([verificacion_corrida3.md](verificacion_corrida3.md)).
