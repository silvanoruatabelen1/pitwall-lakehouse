# SPEC-001: Ingesta OpenF1 → volumen de Unity Catalog

**Versión:** 0.1 · **Estado:** borrador · **Relacionada con:** SPEC-000 (RF-01 a RF-04, RNF-05), SPEC-002

## 1. Propósito
Descubrir las sesiones de carrera y extraer cada endpoint hacia el volumen de landing sin modificar los datos, de forma idempotente y respetando el límite de tasa de la API.

## 2. Alcance
**Hace:** descubrimiento, extracción por (sesión, endpoint), compresión, subida al volumen, manifiesto de control.
**No hace:** parseo a tablas, tipado ni deduplicación (Bronze y Silver).
**Dónde corre:** paquete Python `ingestion/`, ejecutado por GitHub Actions (y localmente para pruebas). No corre dentro de Databricks porque Free Edition restringe el acceso saliente.

## 3. Entradas y salidas
| | Descripción | Formato | Ubicación |
|---|---|---|---|
| Entrada | Parámetros: `seasons`, `session_type`, `endpoints`, `force` | Inputs del workflow / argumentos CLI | GitHub Actions |
| Entrada | Respuestas de OpenF1 | JSON | `https://api.openf1.org/v1/<endpoint>?session_key=N` |
| Salida | Datos crudos | JSON Lines gzip | `/Volumes/pitwall/raw/landing/openf1/endpoint=X/season=YYYY/session_key=N/part-0000.json.gz` |
| Salida | Manifiesto de control | JSON Lines (append) | `/Volumes/pitwall/raw/landing/_control/manifest.jsonl` |

El particionado empieza por `endpoint` porque Auto Loader lee un directorio por tabla Bronze.

## 4. Comportamiento
1. **Lock:** el workflow usa un grupo de concurrencia de GitHub Actions para que nunca corran dos ingestas a la vez.
2. **Manifiesto:** descarga el manifiesto actual desde el volumen (si no existe, parte vacío).
3. **Descubrimiento:** consulta `sessions` por año y tipo para cada temporada; descarta sesiones terminadas hace menos de 24 h [SUPUESTO: plazo de estabilización, confirmar en S1].
4. **Pendientes:** para cada (sesión, endpoint), es pendiente si no figura como `SUCCEEDED` en el manifiesto, o siempre si `force=true`.
5. **Extracción:** por cada pendiente, consulta el endpoint con `session_key`. Ante 429 o 5xx reintenta con backoff exponencial y jitter (base 1 s, máximo 5 intentos). Entre solicitudes respeta un intervalo mínimo para no superar el límite.
6. **Escritura:** escribe el JSON Lines gzip en un archivo local, calcula sha256 y cantidad de registros, y lo sube al volumen en su ruta final (subida única por archivo; Auto Loader sólo ve archivos completos).
7. **Registro:** agrega una línea al manifiesto con `session_key`, `endpoint`, `status`, `record_count`, `bytes`, `sha256`, `path`, `extracted_at`, `api_url`, `run_id`.
8. **Cierre:** sube el manifiesto actualizado y publica un resumen en el log del workflow.

## 5. Casos borde y fallas
| Caso | Comportamiento esperado |
|---|---|
| Endpoint sin datos | Archivo vacío + `SUCCEEDED` con `record_count = 0`; no es error |
| 429 persistente | `FAILED` para ese par; la corrida continúa con los demás y termina con código de error si hubo fallas |
| Respuesta no JSON o estructura inesperada | `FAILED` con motivo; no se sube archivo |
| Falla al subir al volumen | `FAILED`; el archivo no queda registrado como exitoso |
| Reejecución sin `force` | No hay llamadas a la API para pares `SUCCEEDED` (RF-04) |
| Reejecución con `force` | Sube un archivo nuevo con sufijo de corrida (`part-<run_id>.json.gz`); Silver deduplica por clave |
| Token de Databricks vencido | El workflow falla al inicio con mensaje claro, antes de llamar a la API |

## 6. Requerimientos no funcionales específicos
- Logs estructurados: `session_key`, `endpoint`, `status`, `record_count`, `duration_ms`, `attempts`.
- Funciones puras (construcción de rutas, cálculo de pendientes, backoff) separadas de la entrada/salida, con tests.
- Secretos sólo por variables de entorno (`DATABRICKS_HOST`, `DATABRICKS_TOKEN`).

## 7. Criterios de aceptación
- **CA-01:** ingestar una carrera produce un archivo por endpoint en la ruta especificada y una línea `SUCCEEDED` por endpoint. Evidencia: listado del volumen y extracto del manifiesto.
- **CA-02:** reejecutar sin `force` no realiza llamadas a la API para esos pares. Test con mocks.
- **CA-03:** ante un 429 simulado, reintenta con espera creciente y termina bien. Test.
- **CA-04:** un endpoint vacío no se registra como error. Test.
- **CA-05:** dos disparos simultáneos del workflow no corren en paralelo. Evidencia: configuración de concurrencia y captura.
- **CA-06:** el backfill 2023–2025 termina sin superar el límite de la API. Evidencia: log de la corrida.

## 8. Supuestos y preguntas abiertas
- [SUPUESTO] Límite de OpenF1 para datos históricos sin autenticación (verificar en S1).
- [SUPUESTO] Una solicitud por (sesión, endpoint) devuelve todos los registros, sin paginación (verificar midiendo laps en S1).
- [PREGUNTA] ¿Free Edition permite autenticación con principal de servicio para CI en lugar de token personal? Decidir en ADR.

## 9. Historial
| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 29/11/2026 | Borrador inicial (versión Databricks) |
