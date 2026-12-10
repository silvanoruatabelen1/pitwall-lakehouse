# Controles previos al despliegue de S3 (10/12/2026)

## Sin restos de las pruebas de medición

Las pruebas de Auto Loader crearon el volumen `pitwall.bronze.s3_probe_tmp` y el notebook
`pitwall_s3_probe` en la carpeta del usuario, y los borraron al terminar.

`SHOW VOLUMES IN pitwall.bronze` y `SHOW TABLES IN pitwall.bronze`: 0 filas cada uno.

Carpeta del usuario en el workspace, recorrida completa antes del despliegue:

```
DIRECTORY  /Users/<usuario>/.bundle
DIRECTORY  /Users/<usuario>/.bundle/pitwall-lakehouse
DIRECTORY  /Users/<usuario>/.bundle/pitwall-lakehouse/dev
DIRECTORY  /Users/<usuario>/.bundle/pitwall-lakehouse/dev/files        (vacía)
DIRECTORY  /Users/<usuario>/.conversations
FILE       /Users/<usuario>/.conversations/assistant-settings.json
DIRECTORY  /Users/<usuario>/.db_internal
DIRECTORY  /Users/<usuario>/.db_internal/notebook
DIRECTORY  /Users/<usuario>/.db_internal/notebook/spaces
FILE       /Users/<usuario>/.db_internal/notebook/spaces/index.json
FILE       /Users/<usuario>/.db_internal/notebook/spaces/sql-editor.json
DIRECTORY  /Users/<usuario>/Drafts
NOTEBOOK   /Users/<usuario>/Drafts/New Notebook 2026-12-01 09:15:57    (anterior a las pruebas)
```

## Validación y plan

`databricks bundle validate`: `Validation OK!`

`databricks bundle plan`:

```
create jobs.pitwall_job
create volumes.autoloader_state

Plan: 2 to add, 0 to change, 0 to delete, 0 unchanged
```

## Reset después de la primera corrida (10/12/2026)

La primera corrida 1 cargó los datos completos pero terminó en `FAILED`: `ingest_endpoint` leía
`progress["numInputRows"]`, que venía en `None`
(`verificacion_corrida1_fallida.json`). Corregido el código, se borraron las 8 tablas de
`pitwall.bronze` y las carpetas `checkpoint` y `schema` de cada endpoint para repetir la carga
desde cero y probar que la métrica mide filas. El volumen `autoloader_state` se conservó y
`raw.landing` no se tocó. Resultado: 0 tablas, 0 entradas de estado, y un plan de despliegue de
0 para crear, 0 cambios y 0 borrados.

Las salidas de las corridas válidas son `verificacion_corrida1.*` y `verificacion_corrida2.*`.
