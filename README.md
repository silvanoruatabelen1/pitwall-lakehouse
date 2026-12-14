# Pit Wall Lakehouse

**¿Cuánto cuesta parar en boxes en cada circuito, cuánto se degrada cada compuesto y cuándo funciona un undercut?**

Proyecto para responder esas preguntas con un lakehouse en Databricks y datos públicos de Fórmula 1 (OpenF1).

**Arquitectura prevista:** extracción programada e idempotente en GitHub Actions hacia un volumen de Unity Catalog, ingesta incremental con Auto Loader, arquitectura medallion sobre Delta Lake, calidad declarativa con Lakeflow, SQL analítico y despliegue como código con Databricks Asset Bundles.

> **Estado:** en construcción. La tabla distingue lo implementado de lo previsto.

| Componente | Estado | Evidencia |
|---|---|---|
| Plataformas y repositorio (S0) | Implementado | [Catálogo y esquemas](evidence/s0-02-show-schemas.png), [volumen](evidence/s0-03-volumen-landing.png), [CI](evidence/s0-04-ci-verde.png) |
| Exploración y contrato de datos (S1) | Implementado sobre una muestra de 10 sesiones | [Contrato de datos](docs/data_contract.md), [acceso saliente desde serverless](evidence/s1/egress_test_serverless_openf1_2026-12-01.png) |
| Extractor en GitHub Actions → volumen (S2) | Implementado, bajo demanda (`workflow_dispatch`). Probado con mocks (182 tests). Corrida **local** real de una carrera (Sakhir 2024, `session_key=9472`) hasta el volumen: 8 de 8 en `SUCCEEDED`, hash crudo y canónico iguales a los de S1 (comparación manual, no archivada) y una reejecución con 0 solicitudes a la API. El workflow `ingest.yml` corrió en Actions: un dry-run de la 9472 (0 solicitudes, 7 pares omitidos) y una corrida real de Spa 2024 (`session_key=9574`): 6 de 6 en `SUCCEEDED`, 6 solicitudes, manifiesto de 8 a 14 líneas con las 8 anteriores intactas, y hash crudo y canónico iguales a una descarga nueva hecha en local (comparación manual, no archivada). Reejecución real en Actions de la 9574 (sin dry-run ni `force`): 0 solicitudes, 7 pares omitidos y manifiesto sin cambios (14 líneas, mismos bytes). Backfill real de 2024 en Actions (sin `session_keys` ni dry-run): 133 solicitudes (1 de descubrimiento y 132 pares), 24 de 24 carreras con sus 6 endpoints (144 archivos), manifiesto de 146 líneas con 146 `SUCCEEDED`, 0 `EMPTY` y 0 `FAILED`, las 14 anteriores intactas byte a byte y tamaño de cada archivo igual al del manifiesto (verificado contra el volumen). Backfill real de 2025 en Actions (run `49282005168-1`): 146 solicitudes, 146 `SUCCEEDED`, 0 `EMPTY` y 0 `FAILED`, 24 carreras con sus 6 endpoints y los 2 catálogos; es la primera escritura en vivo con el sufijo de corrida (`part-<run_id>.json.gz`, nombre igual al `run_id` de cada línea). Manifiesto de 146 a 292 líneas con las 146 anteriores intactas byte a byte (contra la copia del Paso 0) y líneas y bytes de cada archivo nuevo iguales a `record_count` y `bytes` (verificado contra el volumen). **Sin hacer:** el backfill de 2023, la ejecución programada (SPEC-002), `force` en Actions y los reintentos ante 429 o 404 contra la API real (sólo con mocks) | [Listado del volumen](evidence/s2/volumen_landing.txt), [manifiesto](evidence/s2/manifest_9472.jsonl), [reejecución](evidence/s2/reejecucion_9472.jsonl), [tests](tests/test_extractor_run.py) |
| Bronze con Auto Loader (S3) | Implementado y desplegado con Databricks Asset Bundles (`pitwall_job`, ejecución manual). Carga real de 2024 en 8 tablas de `pitwall.bronze` con linaje: 35.155 filas desde 146 archivos, iguales al manifiesto archivo por archivo y clave por clave, sin filas en `_rescued_data` ni linaje nulo. Una segunda corrida sin archivos nuevos leyó 0 filas, no hizo commits de datos y dejó los conteos sin cambios. El primer intento terminó en `FAILED` por un error en la métrica de filas, ya corregido; la carga válida es la que se hizo después de resetear Bronze. Probado con mocks (13 tests). Carga incremental de 2025 sobre las tablas ya creadas (corrida 4, un intento, 100 s de tarea): 34.908 filas desde 146 archivos nuevos, un commit Delta por tabla con exactamente el `record_count` de cada endpoint; Bronze pasó a 70.063 filas y 292 archivos, iguales al manifiesto archivo por archivo y clave por clave, con las filas de 2024 sin cambios, 0 filas rescatadas, 0 linaje nulo, 0 diferencias entre ruta y contenido y 0 archivos huérfanos. Una corrida 5 sin archivos nuevos leyó 0 filas y no hizo commits de datos. Antes de cargar se relevaron los tipos JSON de 2025 contra 2024 y contra las columnas de Bronze: sin campos nuevos ni tipos distintos. La verificación (`exploration/s3_verify.py`, `tests/test_verification.py`) se ejecutó por primera vez contra datos reales en esta corrida. **Sin hacer:** la evolución de esquema en las tablas Delta (medida sólo en una prueba que escribía Parquet; 2025 no trajo columnas nuevas), 2023 y la ejecución programada | [Corrida 1](evidence/s3/verificacion_corrida1.md), [corrida 2](evidence/s3/verificacion_corrida2.md), [relevamiento de 2025](evidence/s3/paso0_2025.md), [corrida 4](evidence/s3/verificacion_corrida4.md), [corrida 5](evidence/s3/verificacion_corrida5.md), [mediciones de Auto Loader](evidence/s3/paso0_autoloader.md), [job](resources/bronze.yml), [tests](tests/test_bronze.py) |
| Silver con Lakeflow y expectativas (S4) | Previsto | — |
| Gold: pérdida en boxes y degradación (S5) | Previsto | — |
| Orquestación con Lakeflow Jobs y bundles (S6) | Previsto | — |
| Undercut (S7), Snowflake + dbt opcional (S8), publicación (S9) | Previsto | — |

## Entorno local
Python **3.11** (declarado en `.python-version`, el mismo del CI). Con [uv](https://docs.astral.sh/uv/):

```text
uv venv --python 3.11 --seed .venv
uv pip sync requirements-dev.txt
uv pip install --no-deps -e .
.venv\Scripts\python -m pytest
```

`requirements-dev.txt` fija las versiones exactas con hash. Se regenera con `uv pip compile pyproject.toml --extra dev --python-version 3.11 --universal --generate-hashes -o requirements-dev.txt`. `requirements.txt` fija sólo las de ejecución (lo usa el workflow de ingesta) y se regenera igual, sin `--extra dev`. Las acciones del workflow están fijadas por SHA de commit.

## Documentación
- [Contrato de datos](docs/data_contract.md) y [exploración de OpenF1](exploration/README.md)
- [Especificaciones](docs/specs) y [plan por sprints](docs/plan_por_sprints.md)
- [Decisiones de arquitectura](docs/decisions)
- [Guía de estudio](docs/guia/index.html)

## Fuente y atribución
Datos de [OpenF1](https://openf1.org/), proyecto comunitario no oficial, bajo licencia [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) (según el `LICENSE` de su repositorio; la documentación no aclara si alcanza a los datos de la API y este proyecto se comporta como si lo hiciera). Se cita la fuente, el uso es no comercial y lo derivado que se redistribuye (evidencia y [recortes de los tests](tests/fixtures/openf1/README.md)) lleva la misma licencia. Siguen abiertas la decisión sobre las fixtures reales ([ADR-003](docs/decisions/ADR-003-fixtures-y-licencia-de-datos.md)) y la licencia del código, que todavía no se eligió: hasta entonces el repositorio no tiene `LICENSE`.

## Aclaraciones
Proyecto personal sin fines comerciales, con datos públicos de OpenF1, desarrollado en Databricks Free Edition. No está asociado a la Fórmula 1, la FIA ni ningún equipo, y no representa trabajo para ninguna empresa.
