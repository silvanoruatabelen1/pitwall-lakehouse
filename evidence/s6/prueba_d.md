# Prueba D: reextracción forzada de una sesión desde Actions (2026-12-27)

Código: rama `s6-orquestacion` en el commit `418a1ce`. Corrida de `ingest.yml` disparada a mano
desde la rama con `seasons=2024`, `session_keys=9574` (Spa 2024), `force=true`, `dry_run=false`,
`run_databricks=false`. Antes se comprobó que la última corrida en `dry_run` de la rama había
terminado en verde, paso del token incluido. Se sacó la foto previa de Bronze (filas por archivo),
Silver (conteo y hash de negocio, por tabla y por sesión) y Gold (fila por fila), más una copia del
manifiesto.

## El workflow

| Job | Resultado |
|---|---|
| `extract` | `success`: 8 solicitudes nuevas en el manifiesto, todas `SUCCEEDED` (6 de la sesión y los catálogos `sessions` y `meetings` de 2024) |
| `run-job` | `success`: corrió `databricks bundle run pitwall_job` porque se subieron archivos de sesión |
| `token` | `success`, paso «Vencimiento del token» incluido |

`pitwall_job` terminó en `SUCCESS` en 279 s, todas las tareas al primer intento: bronze 68 s,
silver 122 s, gold 36 s, quality 44 s. La corrida de Actions no deja ver el log sin autenticación,
así que el conteo de 8 solicitudes sale del manifiesto (una entrada por solicitud), no del log.

## Hashes contra la extracción anterior

El sha256 de la respuesta cruda de cada una de las 8 solicitudes es **igual** al de la extracción
anterior de esa misma sesión o catálogo, con la misma cantidad de filas:

| Endpoint | Filas |
|---|---|
| drivers | 20 |
| laps | 842 |
| stints | 58 |
| pit | 34 |
| race_control | 23 |
| weather | 137 |
| sessions (2024) | 24 |
| meetings (2024) | 25 |

OpenF1 no cambió ningún dato ni quitó ninguna columna (tampoco `pit_duration`). Por eso Silver (sin
linaje) y Gold tenían que quedar iguales. Esta prueba **no** cubre el caso en que OpenF1 cambia un
dato entre dos extracciones: no apareció ninguno.

## Qué cambió y qué no

- **Bronze**: +8 archivos nuevos y +1 163 filas (20 + 842 + 58 + 34 + 23 + 137 + 25 + 24), sin
  archivos desaparecidos ni filas cambiadas en los existentes. Es append-only, como corresponde.
- **Silver usa los archivos nuevos**: para la sesión 9574, las filas de `drivers`, `laps`, `stints`,
  `pit_stops`, `race_control` y `weather`, y las de los catálogos 2024 de `sessions` y `meetings`,
  vienen todas del archivo `part-52179839466-1.json.gz` (la extracción vieja ya no aporta ninguna).
- **Silver sin cambios**: las 16 tablas con el mismo conteo y hash de negocio; 0 sesiones con
  cambios. Ninguna otra sesión se tocó (CA-05).
- **Gold**: las 8 tablas idénticas fila por fila, `agg_pit_loss` incluida.
- **Reporte de calidad de la corrida**: 181 controles, 0 errores, las mismas 4 advertencias de Silver
  de siempre (DQ-03 186, DQ-04 2, DQ-05 rango 25, DQ-05 solapamiento 1). Cuarentena en 0.

## Identidad Bronze = Silver + cuarentena + descartes

Cierra en las 8 tablas, ahora con descartes mayores que 0: son las filas de la extracción vieja,
reemplazada por la nueva.

| Tabla | Bronze | Silver | Cuarentena | Descartes |
|---|---|---|---|---|
| drivers | 978 | 958 | 0 | 20 |
| laps | 53 736 | 52 894 | 0 | 842 |
| stints | 2 685 | 2 627 | 0 | 58 |
| pit_stops | 1 680 | 1 646 | 0 | 34 |
| race_control | 4 413 | 4 390 | 0 | 23 |
| weather | 7 587 | 7 450 | 0 | 137 |
| sessions | 72 | 48 | 0 | 24 |
| meetings | 75 | 50 | 0 | 25 |

Además, `bronze_igual_al_manifiesto` da ok en las 8 (Bronze coincide con la suma del manifiesto).

## Qué probó para el token del CI

En esta corrida el token `github-actions-pitwall-ene2027` hizo desde Actions: subida de archivos al
volumen, `bundle run` y la consulta de tokens. Falta el `bundle deploy`, que se ejerce recién con la
primera corrida de `deploy.yml` (prueba E).
