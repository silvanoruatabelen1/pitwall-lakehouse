# SPEC-001: Ingesta OpenF1 → volumen de Unity Catalog

**Versión:** 0.3 · **Estado:** borrador · **Relacionada con:** SPEC-000 (RF-01 a RF-04, RNF-05), SPEC-002

## 1. Propósito
Descubrir las sesiones de carrera y extraer cada endpoint hacia el volumen de landing sin modificar los datos, de forma idempotente y respetando el límite de tasa de la API.

## 2. Alcance
**Hace:** descubrimiento, extracción por (sesión, endpoint) y de los catálogos por temporada, compresión, subida al volumen, manifiesto de control.
**No hace:** parseo a tablas, tipado ni deduplicación (Bronze y Silver).
**Dónde corre:** paquete Python `ingestion/`, ejecutado por GitHub Actions (y localmente para pruebas). No corre dentro de Databricks por cuota (esperar el límite de tasa consumiría cómputo serverless diario) y por no depender de una lista de dominios permitidos que no es pública. El acceso saliente de serverless a OpenF1 se verificó el 01/12/2026 (una solicitud, un workspace), de modo que no es una restricción efectiva para este dominio.

## 3. Entradas y salidas
| | Descripción | Formato | Ubicación |
|---|---|---|---|
| Entrada | Parámetros: `seasons`, `session_keys` (opcional), `endpoints`, `dry_run`, `force`. El filtro de sesión es fijo: `session_name = 'Race'` | Inputs del workflow / argumentos CLI | GitHub Actions |
| Entrada | Respuestas por sesión (drivers, laps, stints, pit, race_control, weather) | JSON | `https://api.openf1.org/v1/<endpoint>?session_key=N` |
| Entrada | Catálogos por temporada (meetings, sessions) | JSON | `https://api.openf1.org/v1/<endpoint>?year=YYYY` |
| Salida | Datos crudos por sesión | JSON Lines gzip | `/Volumes/pitwall/raw/landing/openf1/endpoint=X/season=YYYY/session_key=N/part-<run_id>.json.gz` |
| Salida | Catálogos por temporada | JSON Lines gzip | `/Volumes/pitwall/raw/landing/openf1/endpoint=meetings/season=YYYY/part-<run_id>.json.gz` (y `endpoint=sessions/...`) |
| Salida | Manifiesto de control | JSON Lines | `/Volumes/pitwall/raw/landing/_control/manifest.jsonl` |

Toda escritura lleva el sufijo de la corrida (`<GITHUB_RUN_ID>-<intento>` en Actions, `local-AAAAMMDDTHHMMSSZ` en local), también la primera. Así una corrida no sobrescribe los archivos de las anteriores, que Auto Loader no volvería a leer. Los `part-0000.json.gz` escritos antes de esta regla quedan como están; el campo `path` del manifiesto registra la ruta real de cada extracción.

El particionado empieza por `endpoint` porque Auto Loader lee un directorio por tabla Bronze. `meetings?session_key=N` responde 404 (medido en S1), por eso `meetings` y `sessions` se tratan como catálogos por temporada y no por sesión. La respuesta del descubrimiento se guarda como catálogo `sessions`. Las URL se arman sólo desde plantillas validadas (módulo `ingestion/openf1_urls.py`): la API devuelve el mismo 404 byte a byte para "sin resultados" y para un filtro inválido, de modo que la distinción se hace antes de enviar la solicitud, no al interpretar la respuesta.

## 4. Comportamiento
1. **Lock:** el workflow usa un grupo de concurrencia de GitHub Actions para que nunca corran dos ingestas a la vez.
2. **Manifiesto:** descarga el manifiesto actual desde el volumen (si no existe, parte vacío). Se reescribe completo en cada corrida (descargar, agregar líneas, subir) y la concurrencia garantiza un solo escritor.
3. **Descubrimiento:** consulta `sessions` por año con `session_name = 'Race'`; descarta las sesiones con `is_cancelled` y las terminadas hace menos de 24 h (estabilización medida en una carrera, sin diferencias entre ~20 h y ~69 h: SPEC-002 §8).
4. **Pendientes:** para cada (sesión, endpoint por sesión) y cada (temporada, catálogo), manda la última línea del par en el manifiesto: es pendiente si no tiene ninguna, si es `FAILED`, si es `EMPTY` dentro del plazo de reintento (sección 5), o siempre si `force=true`. El catálogo `meetings` de una temporada vuelve a quedar pendiente cuando aparece una sesión nueva de esa temporada, y el catálogo `sessions` se vuelve a escribir cuando su respuesta cambia; en los dos casos se sube un archivo nuevo y el anterior no se toca.
5. **Extracción:** por cada pendiente, consulta el endpoint. Intervalo mínimo de 2,5 s entre solicitudes, secuencial (el límite de 30 solicitudes por minuto es el que cita el contrato de datos; fuente a confirmar y sin cabeceras de tasa). Ante 429 o 5xx reintenta con backoff exponencial y jitter (base 1 s, máximo 5 intentos). Un 404 no se reintenta dentro de la corrida.
6. **Escritura:** si hay datos, escribe el JSON Lines gzip en un archivo local, calcula sha256 y cantidad de registros, y lo sube al volumen en su ruta final (subida única por archivo; Auto Loader sólo ve archivos completos). Si la respuesta es 404 no se sube archivo.
7. **Registro:** agrega una línea al manifiesto con `session_key` (o `season` en catálogos), `endpoint`, `season`, `status` (`SUCCEEDED`, `EMPTY` o `FAILED`), `record_count`, `bytes` (del archivo subido), `sha256` (del cuerpo crudo), `path`, `extracted_at`, `api_url`, `run_id`, `reason`. El hash a registrar (crudo o canónico) se fija con el contrato de datos; en la muestra de S1 seis de seis re-descargas fueron idénticas.
8. **Cierre:** sube el manifiesto actualizado y publica un resumen en el log del workflow.

Volumen del backfill 2023–2025 calculado en S1: 426 solicitudes (70 sesiones × 6 endpoints + 6 catálogos), 17,8 minutos como mínimo a 2,5 s. El tamaño comprimido de 2023–2025 es de unos 3,1 MB (medido con Python 3.11; con 3.14 la diferencia fue menor al 2 %).

## 5. Casos borde y fallas
| Caso | Comportamiento esperado |
|---|---|
| Respuesta 404 ("sin resultados") | Estado `EMPTY`, no `SUCCEEDED`; no se sube archivo; vuelve a quedar pendiente en las corridas siguientes, hasta 3 corridas o 7 días desde el fin de la sesión [propuesta, sin medir; ver la pregunta sobre la cadencia en la sección 8]. Agotado el plazo: `FAILED` en el catálogo `sessions` y en los endpoints obligatorios (`drivers`, `laps`, `stints`) [criterio tomado del contrato de datos de S1; confirmar qué hacer con una temporada que todavía no tiene sesiones], y `EMPTY` confirmado en los demás (hay carreras sin filas en `pit` pese a tener vueltas de salida registradas) |
| 404 por filtro inválido (por ejemplo `meetings?session_key=N`) | Mismo código y mismo cuerpo que "sin resultados": el cliente sólo arma URLs desde plantillas validadas y un test de contrato fija el comportamiento |
| 200 con lista vacía | `SUCCEEDED` con `record_count = 0` [no observado en la muestra] |
| Otro 4xx (distinto de 404 y 429) | `FAILED` con el cuerpo de la respuesta como motivo; no se reintenta [criterio del clasificador desarrollado en S1] |
| 429 persistente | `FAILED` para ese par; la corrida continúa con los demás y termina con código de error si hubo fallas |
| Respuesta no JSON o estructura inesperada | `FAILED` con motivo; no se sube archivo |
| Falla al subir al volumen | `FAILED`; el archivo no queda registrado como exitoso |
| La ingesta muere (cancelación, tiempo agotado), falla la subida del manifiesto o una subida da error después de haber escrito el archivo | Quedan archivos en el volumen sin línea `SUCCEEDED` (una falla normal no los deja: el manifiesto se guarda igual). Como los nombres llevan el sufijo de la corrida, la corrida siguiente no los pisa y Bronze los carga igual (archivos huérfanos); Silver podría tomar uno como última extracción de su par [diseñado, no probado]. Se detectan comparando los `_source_file` de Bronze con las `path` del manifiesto: `exploration/s3_verify.py` lo informa [la comparación tiene tests; la lectura de Bronze no se probó contra datos reales]; el reporte de calidad lo incorporará en S6 [previsto] |
| Reejecución sin `force` | No hay llamadas a la API para pares `SUCCEEDED` (RF-04) |
| Reejecución con `force` | Vuelve a pedir los pares aunque estén hechos y, como toda escritura, sube un archivo nuevo (`part-<run_id>.json.gz`); Silver se queda con la última extracción de cada (sesión, endpoint) o (temporada, catálogo) y deduplica por clave (SPEC-003, sección 7) |
| Token de Databricks vencido | El workflow falla al inicio con mensaje claro, antes de llamar a la API |

## 6. Requerimientos no funcionales específicos
- Logs estructurados: `session_key`, `endpoint`, `status`, `record_count`, `duration_ms`, `attempts`.
- Funciones puras (construcción de rutas y URL, clasificación de respuestas, cálculo de pendientes, backoff) separadas de la entrada/salida, con tests.
- Secretos sólo por variables de entorno (`DATABRICKS_HOST`, `DATABRICKS_TOKEN`).
- User-Agent identificable con la URL del repositorio, sin datos personales. Intervalo mínimo de 2,5 s; nunca se prueba el límite superándolo.
- Tests de contrato con fixtures que fijan el comportamiento de la API ante 404 y ante filtros inválidos.
- Entorno reproducible: Python 3.11, dependencias con hashes obligatorios y acciones de CI fijadas por SHA.

## 7. Criterios de aceptación
- **CA-01:** ingestar una carrera produce un archivo por endpoint en la ruta especificada y una línea `SUCCEEDED` por endpoint (o `EMPTY` en los endpoints no obligatorios sin datos). Evidencia: listado del volumen y extracto del manifiesto.
- **CA-02:** reejecutar sin `force` no realiza llamadas a la API para los pares `SUCCEEDED`. Test con mocks.
- **CA-03:** ante un 429 simulado, reintenta con espera creciente y termina bien. Test.
- **CA-04:** una respuesta 404 se registra como `EMPTY` y no como error, y se reintenta dentro del plazo definido. Test.
- **CA-05:** dos disparos simultáneos del workflow no corren en paralelo. Evidencia: configuración de concurrencia y captura.
- **CA-06:** el backfill 2023–2025 (426 solicitudes) termina sin superar el límite de la API. Evidencia: log de la corrida.
- **CA-07:** un test de contrato distingue "sin resultados" de "filtro inválido" con fixtures reales recortadas. Estado: implementado en S1 mediante la clasificación previa al envío (`ingestion/openf1_urls.py`, `tests/test_openf1_urls.py`); el reintento de CA-04 queda para S2.

## 8. Supuestos y preguntas abiertas
- [VERIFICADO PARCIAL] Límite de OpenF1: el contrato cita 30 solicitudes por minuto; la página de documentación leída el 30/11/2026 y releída el 04/12/2026 no lo declara y una cifra igual aparece en una fuente de terceros, por lo que hay que confirmar la fuente (consulta directa a OpenF1, pendiente). No hay cabeceras de tasa. En 93 intentos de S1 el máximo fue 25 en 60 s, sin 429.
- [NO VERIFICADO EN GENERAL] Ausencia de paginación o truncamiento: sólo hay indicios en `laps` (el informe de S1 no lista truncamiento en 10 sesiones, pero no se midió el tope de registros por endpoint). Mitigación en S2: el manifiesto guarda `record_count` y `sha256`, y la comparación entre re-descargas detecta cambios; un tope silencioso no se detectaría de otro modo. Aparte, `laps` trae filas incompletas y vueltas faltantes (SPEC-003).
- [MEDIDO, ALCANCE LIMITADO] Plazo de estabilización de 24 h: una sola carrera y nada antes de las 20 h (SPEC-002 §8).
- [PREGUNTA] Cadencia del reintento: con la ejecución semanal de SPEC-002, "3 corridas o 7 días" equivale en la práctica a unas dos oportunidades (el martes siguiente y el posterior). Definir si el plazo se cuenta en corridas o en días, o si se agrega una segunda ejecución semanal, una vez medida la estabilización.
- [SIN MEDIR] Si un par se extrae más de una vez (con `force` o porque quedó pendiente), una fila borrada en la fuente podría conservarse en Silver; como toda extracción escribe un archivo nuevo, Silver toma la última por (sesión, endpoint) (diseñado, no probado).
- [NO VERIFICADO] Un volumen se escribe subiendo el objeto completo, por eso el manifiesto se reescribe entero; confirmar contra la documentación de la Files API en S2.
- [PREGUNTA] ¿Free Edition permite autenticación con principal de servicio o un token con expiración para CI en lugar de token personal? La federación de identidad de GitHub exige un principal de servicio en la cuenta y Free Edition no tiene consola de cuenta. Decidir con el ensayo y el ADR de CI.
- [NOTA] Licencia de la fuente: CC BY-NC-SA 4.0 en el repositorio de OpenF1; alcance sobre los datos de la API no explícito (ver SPEC-000, sección 6). El tratamiento de las fixtures reales se decide en el ADR-003.

## 9. Historial
| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 29/11/2026 | Borrador inicial (versión Databricks) |
| 0.2 | 04/12/2026 | Incorpora hallazgos de S1 medidos el 01/12/2026 sobre 10 sesiones: 404 como `EMPTY` con reintento acotado (H1); `meetings` y `sessions` como catálogos por temporada (H2); filtro `session_name = 'Race'` y sesiones canceladas (H3); límite e intervalo de 2,5 s (H5); justificación de la extracción externa corregida tras verificar el acceso saliente (H13); `force` reemplaza por la última extracción (H14); CA-04 modificado y CA-07 agregado |
| 0.3 | 04/12/2026 | Corrige incoherencias detectadas al cerrar el seguimiento de S1: la ausencia de paginación pasa de verificada a no verificada en general; `sessions` pasa a `FAILED` agotado el plazo, como en el contrato; se agrega el caso de otro 4xx; se documenta la clasificación previa al envío (plantillas de URL) y el estado de CA-07; se agrega la pregunta sobre la cadencia del reintento; se precisan el tamaño medido con Python 3.11 y el entorno reproducible |
