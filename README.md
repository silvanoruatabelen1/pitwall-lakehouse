# Pit Wall Lakehouse

**¿Cuánto cuesta parar en boxes en cada circuito, cuánto se degrada cada compuesto y cuándo funciona un undercut?**

Proyecto para responder esas preguntas con un lakehouse en Databricks y datos públicos de Fórmula 1 (OpenF1). Hoy incluye la preparación de las plataformas, la exploración de la fuente sobre una muestra, el contrato de datos en borrador y una primera pieza del extractor (plantillas de URL con su test). No hay extractor, ni tablas Bronze, Silver o Gold, ni bundle: el lakehouse todavía no está construido.

**Arquitectura prevista:** extracción programada e idempotente en GitHub Actions, ingesta incremental con Auto Loader, arquitectura medallion sobre Delta Lake, calidad declarativa con Lakeflow, SQL analítico y despliegue como código con Databricks Asset Bundles.

> **Estado:** en construcción. La tabla distingue lo implementado de lo previsto.

| Componente | Estado | Evidencia y pendientes |
|---|---|---|
| Plataformas y repositorio (S0) | Implementado | [Catálogo y esquemas](evidence/s0-02-show-schemas.png), [volumen](evidence/s0-03-volumen-landing.png), [herramientas y CLI](evidence/s0-05-herramientas-y-cli.md) y [CI en `main`](evidence/s0-04-ci-verde.png) |
| Contrato de datos OpenF1 (S1) | En curso: contrato v0.2 en borrador | Medido sobre una [muestra intencional](evidence/s1/t2_muestra.md): [perfil por endpoint](evidence/s1/t4_perfil.md), [pruebas](evidence/s1/t5_pruebas.md), [volumetría](evidence/s1/t6_volumetria.md) y [acceso saliente desde serverless](evidence/s1/egress_test.md) (una sola solicitud). Las SPEC 000, 001 y 003 están en v0.2 (borrador) con los hallazgos; ninguna está confirmada porque quedan supuestos sin medir, entre ellos el plazo de 24 h (necesita la carrera del 06/12/2026) y la fuente del límite de tasa. Ver los [pendientes del contrato](docs/data_contract.md#7-pendientes). [Tests y CI de la rama](evidence/s1/ci.md) |
| Extracción en GitHub Actions → volumen (S2) | Previsto. El extractor no existe; sólo hay una pieza previa: `ingestion/openf1_urls.py` (plantillas de URL y clasificación de respuestas) con su test de contrato del 404 (CA-07 de SPEC-001) | El test está en el [resultado de `pytest` y CI de la rama](evidence/s1/ci.md). No hay corrida de extracción, manifiesto ni archivos en el volumen |
| Bronze con Auto Loader (S3) | Previsto | — |
| Silver con Lakeflow y expectativas (S4) | Previsto | — |
| Gold: pérdida en boxes y degradación (S5) | Previsto | — |
| Orquestación con Lakeflow Jobs y bundles (S6) | Previsto | — |
| Undercut (S7) | Previsto | — |
| Módulo Snowflake + dbt, opcional (S8) | Previsto | — |
| QA y publicación (S9) | Previsto | — |

El alcance y los límites de cada archivo se detallan en el [índice de evidencia](evidence/README.md).

## Entorno local
Python **3.11**, el mismo que usa el CI (versión declarada en `.python-version`). Con [uv](https://docs.astral.sh/uv/), que descarga ese Python sin instalarlo en el sistema:

```text
uv venv --python 3.11 --seed .venv
uv pip sync requirements-dev.txt
uv pip install --no-deps -e .
.venv\Scripts\python -m pytest
```

Sin uv, con otro Python 3.11 instalado: `py -3.11 -m venv .venv`, y después `python -m pip install --require-hashes -r requirements-dev.txt` y `python -m pip install --no-deps -e .`.

`requirements-dev.txt` fija las versiones exactas de todas las dependencias, con hash, y es lo que instala el CI. Se regenera con `uv pip compile pyproject.toml --extra dev --python-version 3.11 --universal --generate-hashes -o requirements-dev.txt`. Las acciones del workflow están fijadas por SHA de commit.

## Documentación
- Contrato de datos (borrador): [docs/data_contract.md](docs/data_contract.md)
- Exploración de OpenF1: [exploration/README.md](exploration/README.md)
- Especificaciones: [docs/specs](docs/specs/README.md)
- Decisiones de arquitectura (todas en estado de propuesta): [docs/decisions](docs/decisions/README.md)
- Guía de estudio: [docs/guia/index.html](docs/guia/index.html)

## Fuente y atribución
Datos de [OpenF1](https://openf1.org/), proyecto comunitario no oficial, bajo licencia [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). El `LICENSE` del repositorio de OpenF1 es CC BY-NC-SA 4.0 (leído el 04/12/2026, sin captura archivada en `evidence/`; [detalle en el contrato](docs/data_contract.md#licencia-y-uso-de-los-datos)); la documentación no aclara de forma expresa si esa licencia alcanza a los datos que sirve la API, y este proyecto se comporta como si lo hiciera. Eso implica tres condiciones: **atribución** (citar la fuente, enlazar la licencia e indicar si se modificó el material), **uso no comercial** (este proyecto es de portfolio y sin fines comerciales) y **compartir igual** (lo derivado se redistribuye con la misma licencia o una compatible). La atribución alcanza a los datos y a sus derivados incluidos en el repositorio: la [evidencia](evidence/README.md) y los [recortes usados en los tests](tests/fixtures/openf1/README.md).

Dos decisiones siguen abiertas y son independientes: si las fixtures reales de los tests se mantienen con atribución y aviso de uso no comercial o se reemplazan por sintéticas ([propuesta sin decidir](docs/decisions/ADR-003-fixtures-y-licencia-de-datos.md)), y qué licencia lleva el código del repositorio, que todavía no se eligió. Hasta entonces el repositorio no tiene archivo `LICENSE`.

## Aclaraciones
Proyecto personal sin fines comerciales, con datos públicos de OpenF1, desarrollado en Databricks Free Edition. No está asociado a la Fórmula 1, la FIA ni ningún equipo, y no representa trabajo para ninguna empresa.
