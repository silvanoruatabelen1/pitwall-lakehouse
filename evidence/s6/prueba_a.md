# Prueba A: deploy y corrida completa sin datos nuevos (2026-12-27)

Código: rama `s6-orquestacion` en el commit `a89d51f`, con el CI en verde antes de desplegar.
Corrida de `pitwall_job` completa (bronze, silver, gold, quality), sin archivos nuevos en el volumen.

## Deploy y plan

- Deploy: 1 recurso creado (esquema `pitwall.quality`), 1 cambiado (`pitwall_job`, el mismo job:
  se actualizó, no se recreó), 0 borrados, 2 sin cambios (pipeline Silver y volumen del checkpoint).
- Segundo `plan` tras el deploy: sólo `tasks[silver].disable_auto_optimization`. Persiste porque la
  API no guarda ese campo en una tarea de pipeline: en el job desplegado está en `bronze`, `gold` y
  `quality` y falta en `silver`. Es una diferencia permanente e inocua: explica el "1 changed" de
  cada `plan` desde S4.

## Corrida

Estado `SUCCESS`; `databricks bundle run` devolvió código de salida 0.

| Tarea | Preparación | Ejecución | Total |
|---|---|---|---|
| bronze | 3 s | 57 s | 60 s |
| silver | 0 s | 91 s | 92 s |
| gold | 3 s | 57 s | 60 s |
| quality | 2 s | 56 s | 58 s |
| **job completo** | | | **272 s** |

Bronze no procesó filas nuevas (0 de cada endpoint). Gold, por tabla, en el notebook serverless:
8,2 / 4,8 / 8,4 / 7,9 / 8,6 / 3,4 / 4,0 / 4,8 s (50 s en total; en el warehouse había sido 33 s).

## Gold: comparación fila por fila con el estado real previo

Las tablas de Gold antes de la corrida (calculadas en el warehouse) contra las de después (notebook
serverless). Por clave; exacto en textos, enteros, fechas y booleanos; tolerancia absoluta de 1e-6
en decimales.

- Idénticas, todas las celdas exactas: `model_params`, `dim_circuit`, `race_control_periods`,
  `fct_clean_laps` (45 886 filas), `fct_pit_loss` (1 646), `pit_loss_coverage`, `agg_degradation`.
- Por tolerancia: `agg_pit_loss`. Difieren `pit_loss_mean_s` (12 de 24 celdas) y
  `pit_loss_stddev_s` (14 de 24), con diferencia absoluta máxima de 1,4e-14 y relativa de 6,5e-16.
  Las otras 13 de sus 15 columnas son exactas. Es el orden de suma de los dobles en otro motor.
- `model_params` frente a S5: las 9 filas que S5 ya tenía suman el mismo hash que
  `evidence/s5/verificacion.json`; las dos nuevas son `pit_loss_first_season` y
  `pit_loss_last_season`.

## Silver: Silver se recalcula entera en cada corrida

Conteo y suma de hashes de las columnas de negocio (sin linaje) de las 8 tablas y de sus 8 tablas de
cuarentena, antes y después: las 16 iguales (50 reuniones, 48 sesiones, 958 pilotos, 52 894 vueltas,
2 627 stints, 1 646 paradas, 4 390 mensajes de control, 7 450 mediciones de clima). La cuarentena
tiene 0 filas en las 8 tablas.

## Reporte de calidad

`pitwall.quality.run_report`: 122 controles, 0 errores. 56 de severidad error en verde, 30
advertencias en verde, 32 informativos, y 4 advertencias que fallan, todas de Silver:

| Expectativa | Filas |
|---|---|
| DQ-03 `lap_duration_plausible` (laps) | 186 de 52 894 |
| DQ-04 `compound_conocido` (stints) | 2 de 2 627 |
| DQ-05 `rango_de_vueltas_no_vacio` (stints) | 25 de 2 627 |
| DQ-05 `stints_sin_solapamiento` (stints) | 1 de 2 627 |

Son las mismas cifras que S4 midió con el registro de eventos (`evidence/s4/verificacion_corrida3.md`,
con 0 en `limites_de_vueltas_no_nulos` y en DQ-07). Esta tarea las calcula con SQL sobre las
tablas de Silver ya publicadas, sin leer el registro de eventos: sobre datos reales dan igual.

## Qué no cubre esta prueba

La falla inducida en gold, la falla en silver y el disparo desde Actions son las pruebas B, C y D.
Esta corrida usó el código del commit `a89d51f`, sin los controles Silver a Gold ni la advertencia
de cuarentena, que se agregaron después.
