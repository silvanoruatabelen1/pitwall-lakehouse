# Paso 0 de S3: tres comportamientos de Auto Loader

Documentación leída y prueba en serverless de Free Edition (Spark 4.2.0). Salida completa de la
prueba: [paso0_autoloader.json](paso0_autoloader.json). Se reproduce con `exploration/s3_probe.py`,
que crea un volumen y un notebook temporales y los borra al terminar.

## Documentación oficial

| Tema | Cita | Página |
|---|---|---|
| `cloudFiles.partitionColumns` | "A comma-separated list of Hive-style partition columns that you would like inferred from the directory structure of the files." | [options](https://docs.databricks.com/aws/en/ingestion/cloud-object-storage/auto-loader/options) |
| Columna presente en la ruta y en el contenido | Ninguna de las páginas leídas (options, schema) lo especifica | — |
| Modo de evolución por defecto | "`addNewColumns` mode is the default when a schema is not provided, but `none` is the default when you provide a schema." | [schema](https://docs.databricks.com/aws/en/ingestion/cloud-object-storage/auto-loader/schema) |
| `availableNow` en serverless | "`Trigger.AvailableNow()`. Databricks recommends this trigger mode for serverless compute." | [serverless limitations](https://docs.databricks.com/aws/en/compute/serverless/limitations) |
| Dónde guardar checkpoint y esquema | "Databricks recommends always storing checkpoint and schema evolution information in storage locations managed by Unity Catalog." | [unity-catalog](https://docs.databricks.com/aws/en/ingestion/cloud-object-storage/auto-loader/unity-catalog) |
| Archivo sobrescrito | "With the default setting (`cloudFiles.allowOverwrites = false`), files are processed exactly once. When a file is appended to or overwritten, Auto Loader cannot guarantee which file version will be processed." | [faq](https://docs.databricks.com/aws/en/ingestion/cloud-object-storage/auto-loader/faq) |

La página de límites de Free Edition no menciona Auto Loader, volúmenes ni triggers.

## Medido

| Caso | Resultado |
|---|---|
| `laps` y `race_control` reales (`.json.gz`) | 26 629 y 2 174 filas, 0 con `_rescued_data`, `session_key` igual al de la ruta en todas |
| Tipos inferidos | `bigint`, `double`, `boolean`, `array<bigint>`; las fechas quedan `string`; `season` (de la ruta) es `int`; `qualifying_phase` (sólo nulos) es `string` |
| Segunda pasada sin archivos nuevos | 0 filas de entrada, mismos conteos |
| `partitionColumns=season,session_key`, ruta 111 y contenido 222 | Queda **111** (gana la ruta), tipo `int`, sin aviso ni rescate |
| `partitionColumns=season`, mismo archivo | Queda 222 (contenido), tipo `bigint` |
| Columna nueva sin modo declarado | El stream falla con `UNKNOWN_FIELD_EXCEPTION`; al reiniciar procesa la fila con la columna agregada |
| `1.5` en una columna `bigint` | La columna queda nula y el valor va a `_rescued_data` |
| Un stream fallido dentro de un notebook | La tarea termina `FAILED` aunque la excepción se capture; las celdas siguen ejecutando hasta el final del comando |
| Corrida one-off sin `disable_auto_optimization` | Serverless reintentó sola la tarea fallida (se observó en una primera ejecución de la prueba, no archivada) |
