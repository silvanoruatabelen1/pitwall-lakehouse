# Revisiones del Sprint 1 (01/12/2026)

Resumen de los informes de los subagentes sobre el código y el contrato antes del primer commit del sprint. No es una transcripción. Las revisiones son de sólo lectura y no equivalen a una revisión humana.

## data-quality-reviewer

| Hallazgo | Estado |
|---|---|
| H9 omitía un paso de más de 60 s sin bandera roja (93,2 s) | Corregido |
| H10: la regla de cierre dejaba vueltas neutralizadas como limpias (virtual sin cierre, relanzamientos, fin del auto de seguridad) | Propuesta reescrita; falta implementarla y testearla (S5) |
| El snapshot T0 se tomó unas 43 h después de la carrera y no sirve para el supuesto de 24 h | Declarado; medición pendiente con la carrera del 06/12 |
| H2 sin regla de nueva extracción de `meetings` y `sessions` | Agregada a la propuesta |
| H7: "entrada = `lap_number`" no se midió | Marcado como inferencia |
| Supuestos con veredicto más fuerte que la evidencia | Reclasificados (documentado, parcial, no determinado) |
| La fecha actual cambiaba la muestra al reejecutar | Corregido con una fecha de corte fija |
| Reglas DQ sin acción o incompletas; faltaba la inversa de DQ-09 | Precisadas; se agregó DQ-13 |
| Deduplicación con `force` puede conservar filas eliminadas en la fuente | Agregado como H14 |
| `lap_count_check` sólo lista pilotos con distinta cantidad de filas | Sin cambios |
| `stint_overlaps` ignora rangos nulos y no valida `lap_start <= lap_end` | Sin cambios; no hubo nulos en la muestra |
| La comparación de snapshots usa el anterior más reciente, no T0 | Sin cambios: es lo pedido |

## senior-data-engineer

Sin bloqueantes.

| Mejora | Estado |
|---|---|
| Los errores de red no se reintentaban | Corregido, con test |
| `Retry-After` sin tope | Corregido: si pide más de 120 s la corrida se corta en lugar de insistir antes |
| Escritura de caché no atómica | Corregido |
| El resumen de solicitudes no estaba versionado | Agregado a T3 |
| Errores poco claros si la muestra no cubre una condición | Corregido en la generación de fixtures |
| `finished_races` falla si `date_end` es nulo | Sin cambios |
| Guardar sólo una lista de cabeceras permitidas | Descartado: la tarea pide guardar las cabeceras y la caché no se versiona |

## bundle-reviewer

Sin hallazgos altos ni medios; no encontró secretos ni identificadores en los archivos nuevos o modificados.

| Observación (baja) | Estado |
|---|---|
| Corridas duplicadas sin `concurrency`; job sin límite de tiempo; token persistido por `checkout` | Corregidas |
| Acciones fijadas por etiqueta y herramientas sin versión máxima | Pendiente |

## Otros pendientes

- El entorno local usa Python 3.14.7; la convención y el CI usan 3.11.
- `databricks bundle validate` no aplica todavía: no existe `databricks.yml`.

## Actualización del 04/12/2026

Estado de los pendientes de arriba tras los commits posteriores. Se verificó leyendo `.github/workflows/ci.yml`, `.python-version` y `requirements-dev.txt`; las revisiones no se volvieron a correr, de modo que no son un nuevo informe de `bundle-reviewer`.

| Pendiente | Estado |
|---|---|
| Acciones fijadas por etiqueta y herramientas sin versión máxima | Resuelto en el código: las acciones están fijadas por SHA de commit, el runner es `ubuntu-24.04` y las dependencias están fijadas con versión exacta y hash en `requirements-dev.txt` |
| El entorno local usa Python 3.14.7 | Resuelto: entorno recreado con Python 3.11.18 ([ci.md](ci.md)) |
| `databricks bundle validate` no aplica | Sin cambios: sigue sin existir `databricks.yml` |
| Escáner de secretos en CI (RNF-04) | Sin cambios: pendiente |
