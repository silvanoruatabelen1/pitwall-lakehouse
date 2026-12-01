# Evidencia

Índice de las salidas reales del proyecto. Cada entrada indica qué se ve en el archivo y qué no permite afirmar.

## Sprint 0: plataformas y repositorio

| Archivo | Qué muestra | Alcance y límites |
|---|---|---|
| [s0-01-catalogo-esquemas.png](s0-01-catalogo-esquemas.png) | Catalog Explorer: catálogo `pitwall`, con su descripción y seis esquemas: `bronze`, `default`, `gold`, `information_schema`, `raw` y `silver`. Fechas de creación del 30/11/2026 (08:42 y 08:44). La columna de propietario está tapada. | Demuestra que el catálogo y los esquemas existían al tomar la captura. No muestra las sentencias o los pasos con que se crearon, ni los permisos. |
| [s0-02-show-schemas.png](s0-02-show-schemas.png) | Editor SQL con `SHOW SCHEMAS IN pitwall;` sobre un warehouse serverless 2XS. Devuelve seis filas, con los mismos esquemas de la captura anterior. | Confirma por SQL la lista de esquemas. No muestra la fecha de ejecución ni el contenido de los esquemas. |
| [s0-03-volumen-landing.png](s0-03-volumen-landing.png) | Sentencias `CREATE VOLUME IF NOT EXISTS pitwall.raw.landing` (con comentario) y `DESCRIBE VOLUME`. El segundo resultado muestra el volumen `landing`, catálogo `pitwall`, esquema `raw`, tipo `MANAGED`. Hora visible: 08:46. El propietario está tapado. | Demuestra que el volumen existe. No muestra su contenido, sus permisos ni una escritura de archivos. Por el `IF NOT EXISTS`, la captura no prueba que se haya creado en esa ejecución. |
| [s0-04-ci-verde.png](s0-04-ci-verde.png) | Listado de GitHub Actions con dos corridas del workflow `ci` en `main`, ambas con marca de éxito: commits `9a86f42` y `05e90e0`. | Demuestra el éxito de esas dos corridas. No incluye commits posteriores, el detalle de los pasos ni el nombre del repositorio. El workflow acepta que pytest no encuentre tests (código 5), por lo que el éxito no acredita que se haya probado código. |
| [s0-05-herramientas-y-cli.md](s0-05-herramientas-y-cli.md) | Transcripción de salidas de terminal del 30/11/2026: versiones de Git, Python (3.14.7), Databricks CLI, Claude Code y VS Code; respuesta de `databricks current-user me` con `"active": true` y datos de cuenta reemplazados; resultado "Validation passed" de la validación de los agentes. | Es una transcripción editada, no una captura. Respalda que la CLI respondió con un usuario activo. El comando transcripto no indica perfil ni la salida indica el método de autenticación, de modo que el perfil `pitwall` y OAuth U2M quedan declarados, no demostrados. La nota sobre el almacenamiento del token registra una observación cuya causa no está confirmada. |
| [s0-06-claude-code-delegacion.png](s0-06-claude-code-delegacion.png) | Mensaje de Claude Code que informa la respuesta del subagente `data-quality-reviewer`, en la que describe su función. | Respalda que se informó una delegación a ese subagente. No muestra la invocación ni una revisión de archivos, y no dice nada sobre los demás agentes. |

## Otros archivos

| Archivo | Contenido |
|---|---|
| [.gitkeep](.gitkeep) | Archivo vacío que permite versionar la carpeta. No es evidencia. |

## Convención

Los archivos se nombran `sN-NN-descripcion`, donde `N` es el sprint. No deben incluir tokens, correos, direcciones ni identificadores del workspace o de la cuenta de Databricks. Única excepción: `s0-04-ci-verde.png` muestra el usuario público de GitHub que hizo los push.
