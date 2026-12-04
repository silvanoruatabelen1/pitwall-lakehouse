# Evidencia

Índice de las salidas reales del proyecto. Cada entrada indica qué se ve en el archivo y qué no permite afirmar.

## Sprint 0: plataformas y repositorio

| Archivo | Qué muestra | Alcance y límites |
|---|---|---|
| [s0-01-catalogo-esquemas.png](s0-01-catalogo-esquemas.png) | Catalog Explorer: catálogo `pitwall`, con su descripción y seis esquemas: `bronze`, `default`, `gold`, `information_schema`, `raw` y `silver`. Fechas de creación del 30/11/2026 (08:42 y 08:44). La columna de propietario está tapada. | Demuestra que el catálogo y los esquemas existían al tomar la captura. No muestra las sentencias o los pasos con que se crearon, ni los permisos. |
| [s0-02-show-schemas.png](s0-02-show-schemas.png) | Editor SQL con `SHOW SCHEMAS IN pitwall;` sobre un warehouse serverless 2XS. Devuelve seis filas, con los mismos esquemas de la captura anterior. | Confirma por SQL la lista de esquemas. No muestra la fecha de ejecución ni el contenido de los esquemas. |
| [s0-03-volumen-landing.png](s0-03-volumen-landing.png) | Sentencias `CREATE VOLUME IF NOT EXISTS pitwall.raw.landing` (con comentario) y `DESCRIBE VOLUME`. El segundo resultado muestra el volumen `landing`, catálogo `pitwall`, esquema `raw`, tipo `MANAGED`. Hora visible: 08:46. El propietario está tapado. | Demuestra que el volumen existe. No muestra su contenido, sus permisos ni una escritura de archivos. Por el `IF NOT EXISTS`, la captura no prueba que se haya creado en esa ejecución. |
| [s0-04-ci-verde.png](s0-04-ci-verde.png) | Listado de GitHub Actions con dos corridas del workflow `ci` en `main`, ambas con marca de éxito: commits `9a86f42` y `05e90e0`. | Demuestra el éxito de esas dos corridas. No incluye commits posteriores, el detalle de los pasos ni el nombre del repositorio. El workflow de ese momento aceptaba que pytest no encontrara tests (código 5), por lo que el éxito no acredita que se haya probado código. La versión del workflow del Sprint 1 ya no tiene esa excepción. |
| [s0-05-herramientas-y-cli.md](s0-05-herramientas-y-cli.md) | Transcripción de salidas de terminal del 30/11/2026: versiones de Git, Python (3.14.7, el de ese momento: desde el 04/12/2026 el entorno local usa 3.11, ver [ci.md](s1/ci.md)), Databricks CLI, Claude Code y VS Code; respuesta de `databricks current-user me` con `"active": true` y datos de cuenta reemplazados; resultado "Validation passed" de la validación de los agentes. | Es una transcripción editada, no una captura. Respalda que la CLI respondió con un usuario activo. El comando transcripto no indica perfil ni la salida indica el método de autenticación, de modo que el perfil `pitwall` y OAuth U2M quedan declarados, no demostrados. La nota sobre el almacenamiento del token registra una observación cuya causa no está confirmada. |
| [s0-06-claude-code-delegacion.png](s0-06-claude-code-delegacion.png) | Mensaje de Claude Code que informa la respuesta del subagente `data-quality-reviewer`, en la que describe su función. | Respalda que se informó una delegación a ese subagente. No muestra la invocación ni una revisión de archivos, y no dice nada sobre los demás agentes. |

## Sprint 1: exploración de OpenF1

T1 a T6 los genera `python -m exploration.run_s1` y T7, `python -m exploration.snapshot_latest_race` ([cómo correrlos](../exploration/README.md)). No se editan a mano. `ci.md`, `revisiones.md` y `egress_test.md` se redactan a mano a partir de salidas de terceros o de capturas. Las respuestas crudas quedan en una caché local fuera de Git, de modo que el repositorio no permite recalcular estas cifras sin volver a consultar la API, que puede devolver otros datos.

Límite común a T2, T4, T5 y T6: la muestra es de 10 sesiones elegidas para cubrir casos. Lo observado en ellas no está garantizado para las demás ni sirve para estimar frecuencias.

| Archivo | Qué muestra | Alcance y límites |
|---|---|---|
| [t1_sesiones.md](s1/t1_sesiones.md) | Sesiones por temporada (2023 a 2026) según nombre, tipo y cancelación, y carreras terminadas y no canceladas con corte al 01/12/2026 12:57 UTC; fechas de la última carrera terminada y de la siguiente. | Es lo que informaba la API al descargar. No lista las sesiones una por una, y no verifica que el calendario esté completo. |
| [t2_muestra.md](s1/t2_muestra.md) | Las 10 sesiones de la muestra, con el motivo de elección y las marcas de bandera roja, lluvia, auto de seguridad y virtual. | Las marcas se derivan de `race_control` y `weather`; no se contrastaron con otra fuente. |
| [t3_extraccion.md](s1/t3_extraccion.md) | 84 respuestas usadas por el script (83 con estado 200 y una con 404), cabeceras observadas y un registro acumulado de 93 intentos, sin reintentos y con un máximo de 25 en 60 s. | No se provocó un 429: no demuestra el límite de tasa ni el comportamiento del cliente ante la fuente real cuando se lo supera. El acumulado sale de un registro local no versionado. |
| [t4_perfil.md](s1/t4_perfil.md) | Por endpoint: filas, claves nulas y duplicadas, campos frente a la documentación y a SPEC-003, valores categóricos, huecos, solapamientos, vueltas huérfanas, duraciones de vuelta, tipos y porcentaje de nulos. | `meetings` y `sessions` cubren las cuatro temporadas; el resto, sólo la muestra. La lista de campos documentados está transcripta a mano en `exploration/spec.py`. Un duplicado en cero no prueba que la clave sea única en toda la fuente. |
| [t5_pruebas.md](s1/t5_pruebas.md) | Filtro de `meetings`; campos de `pit` y su relación con las vueltas de salida; mensajes de auto de seguridad y virtual; comparación de `laps` con `session_result`; dos descargas de una sesión con hashes iguales. | La comparación de `laps` no demuestra ausencia de paginación y no dice nada de los demás endpoints. Los mensajes están agregados por texto: no muestra su orden dentro de una sesión. La reproducibilidad se midió en una sesión, con unos 3 minutos entre descargas. |
| [t6_volumetria.md](s1/t6_volumetria.md) | Filas y bytes promedio por carrera sobre 9 carreras, extrapolación por temporadas y duración mínima del backfill. | La extrapolación y la duración son cálculos, no ejecuciones. Los tamaños gzip se midieron con Python 3.11.18 (con 3.14.7 salían menos de 2 % más altos: 3,15 frente a 3,13 MB para 2023 a 2025); el compresor cambia entre versiones y el crudo es idéntico. La cifra de 3,15 MB no está archivada: sólo queda la de 3,13 MB. No mide el tamaño de las tablas Delta ni de Gold. |
| [t7_snapshot_11428_20261201T130124Z.json](s1/t7_snapshot_11428_20261201T130124Z.json) | Snapshot de referencia de la sesión 11428, tomado el 01/12/2026 a las 13:01 UTC: estado, filas, bytes, hash crudo, hash canónico y fecha de descarga de seis endpoints. | Es una sola toma: no hay comparación y no mide estabilidad. El archivo no registra la fecha de la carrera. |
| [egress_test.md](s1/egress_test.md) | Registro de la prueba de acceso saliente: celda ejecutada y resultado `OK 200`, 352 bytes, 0,47 s. | Transcripción de la captura. Una solicitud, un workspace, un momento: no prueba estabilidad, respuestas grandes ni otros destinos. La fecha y el uso de Free Edition son declarados; la región no se registró. |
| [egress_test_serverless_openf1_2026-12-01.png](s1/egress_test_serverless_openf1_2026-12-01.png) | Notebook de Databricks con el selector en `Serverless`, la celda con `GET` a `sessions?session_key=9472`, marca de ejecución correcta a las 09:20 AM y la salida `OK 200 352 bytes 0.47 s`. | La hora no indica zona y la fecha sólo se entrevé en el título recortado de una pestaña. No muestra la edición ni la región del workspace. Mismos límites de alcance que el registro anterior. |
| [ci.md](s1/ci.md) | Tres corridas del workflow `ci` en la rama `s1-contrato-datos` (4 y 5 el 01/12/2026, 6 el 04/12/2026; la última sobre el commit `2b180a3`), todas con estado `success`, y salidas locales de `ruff` y `pytest`: 38 tests con Python 3.14.7 antes del primer commit del sprint y 83 con Python 3.11.18 el 04/12/2026. | Transcripción de la API pública de GitHub, que no devuelve los logs: no se archivó la cantidad de tests ni la versión de Python del runner. La corrida 6 no incluye cambios posteriores a `2b180a3`. La comprobación por mutación del test del 404 está declarada, sin salida archivada. No hay escáner de secretos en el CI (RNF-04 pendiente). |
| [revisiones.md](s1/revisiones.md) | Hallazgos de las revisiones automatizadas del sprint (01/12/2026) y su estado, con una actualización del 04/12/2026 sobre los pendientes que cambiaron. | Es un resumen redactado a mano, no la salida original, y no reemplaza una revisión humana. La actualización del 04/12/2026 se hizo leyendo el workflow y `requirements-dev.txt`; las revisiones no se volvieron a correr. |

## Otros archivos

| Archivo | Contenido |
|---|---|
| [.gitkeep](.gitkeep) | Archivo vacío que permite versionar la carpeta. No es evidencia. |

## Convención

La evidencia de un sprint se guarda con una de estas convenciones, donde `N` es el sprint:

| Ubicación | Nombre | Uso |
|---|---|---|
| `evidence/` | `sN-NN-descripcion` | Capturas y transcripciones sueltas (Sprint 0) |
| `evidence/sN/` | `tN_descripcion.md` | Salidas generadas por script, una por tarea de medición (`t1` a `t6` en S1; aquí `N` es el número de tarea) |
| `evidence/sN/` | `t7_snapshot_<session_key>_<AAAAMMDDThhmmssZ>.json` y `t7_comparacion_<session_key>_<AAAAMMDDThhmmssZ>.md` | Snapshots y sus comparaciones, con fecha UTC (todavía no hay comparaciones) |
| `evidence/sN/` | `descripcion.md` y `descripcion_AAAA-MM-DD.png` | Pruebas manuales: registro y captura |
| `evidence/sN/` | `ci.md`, `revisiones.md` | Resúmenes redactados a mano: CI y revisiones del sprint |

Las salidas derivadas de OpenF1 llevan atribución (CC BY-NC-SA 4.0); en los manifiestos JSON, que no la incluyen, vale la de este índice y la del README.

Los archivos no deben incluir tokens, correos, direcciones ni identificadores del workspace o de la cuenta de Databricks. Única excepción: `s0-04-ci-verde.png` muestra el usuario público de GitHub que hizo los push.
