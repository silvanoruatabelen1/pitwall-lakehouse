# Prueba C: falla en silver y vuelta a verde (2026-12-27)

Código: rama `s6-orquestacion` con el CI en verde. El cambio de prueba fue **temporal y nunca se
commiteó**: `QUARANTINE_TOLERANCE = -1.0` en `src/pitwall/silver.py` (la condición
`_quarantined_rows <= -1 * _total_rows` no se cumple nunca, así que la expectativa del pipeline
falla; es la misma técnica de S4). Se desplegó desde el árbol de trabajo.

## La falla

Se leyó el `silver.py` del workspace tras el deploy: tenía `-1.0`. Luego
`databricks bundle run pitwall_job --only "silver+"` (silver y lo que depende de él).

| Qué | Resultado |
|---|---|
| silver | `FAILED` en **2 intentos** (`max_retries: 1`): el pipeline falla en cada uno |
| gold | `SKIPPED` / `UPSTREAM_FAILED`: no se ejecutó (CA-04) |
| quality | `SKIPPED` / `UPSTREAM_FAILED`: no se ejecutó |
| bronze | `SKIPPED` / `DISABLED`: fuera de la corrida parcial |
| job | `INTERNAL_ERROR` / `FAILED`, 2 min 38 s |
| `databricks bundle run` | **código de salida 1** |
| Gold y Silver tras la falla | las 8 tablas de Gold idénticas y las 16 de Silver con el mismo conteo y hash que antes: Silver conserva su último estado |

El mensaje del pipeline que muestra `bundle run` es genérico (`Please refer to the logs for this
pipeline in the pipelines page`) y no nombra la expectativa. En esta prueba no se leyó el registro
de eventos; en S4 la misma técnica dejó la causa ahí (`evidence/s4/refresh_y_umbral.md`).

## Restauración

El script de la prueba restauró el archivo (`git checkout`) y redesplegó por una trampa de salida,
sin depender de que la corrida terminara bien. Después se comparó **byte a byte** (sha256) cada
archivo regular que sube el bundle contra el del workspace: `src/pitwall/*.py` y `sql/gold/*.sql`,
15 archivos, **15 iguales**, `silver.py` incluido (no basta con que `git diff` quede vacío).
Los notebooks de `pipelines/` no se compararon: el bundle los importa en otro formato.

## Vuelta a verde

`databricks bundle run pitwall_job --only "silver+"` con el umbral real (0,01):

| Tarea | Duración |
|---|---|
| silver | 92 s |
| gold | 68 s |
| quality | 57 s |
| **job** | **217 s**, `SUCCESS`, código de salida 0 |

Quality: 181 controles, 0 errores, las mismas 4 advertencias de Silver de siempre. Gold: las 8
tablas idénticas a la foto previa a la prueba (también `agg_pit_loss`, ya calculada por el mismo
motor). Silver: las 16 tablas iguales.

## Qué no cubre

No se capturó el correo de esta falla (la prueba B ya muestra el formato). Los reintentos de bronze
no se probaron.
