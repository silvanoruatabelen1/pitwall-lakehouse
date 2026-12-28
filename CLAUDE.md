# Pit Wall Lakehouse — guía para Claude Code

## Propósito
Lakehouse en Databricks Free Edition con datos públicos de F1 (OpenF1, 2023+) para estimar pérdida en boxes, degradación de neumáticos y efectividad del undercut. Es un proyecto de portfolio de Belén: el código tiene que ser legible, testeado y explicable en una entrevista. Contexto en `docs/brief.md`, plan en `docs/plan_por_sprints.md`, diseño en `docs/specs/`.

## Reglas
- **Construir primero, documentar al cerrar un bloque.** Las SPEC de `docs/specs/` son el diseño vigente: se leen antes de implementar un componente y se corrigen sólo cuando el código las contradice, sin versiones nuevas ni tabla de historial. No crear ADR, informes de evidencia, índices ni resúmenes de sesión salvo que Belén los pida.
- **Todo como código**: jobs y pipelines con Databricks Asset Bundles (`databricks.yml` y `resources/`). Nada se crea a mano en la interfaz, salvo la configuración inicial del catálogo.
- **Antes de `databricks bundle deploy` o `run`**: ejecutar `databricks bundle validate`, explicar qué se crea o modifica y esperar confirmación. Nunca `bundle destroy` sin confirmación.
- **Límites de Free Edition**: sólo serverless; acceso saliente limitado a una lista de dominios no publicada (`api.openf1.org` desde serverless está verificado: HTTP 200, una vez, el 01/12/2026); un SQL warehouse 2X-Small; máximo 5 tareas de jobs concurrentes; una pipeline activa por tipo; cuota diaria. La extracción de OpenF1 corre en GitHub Actions por la cuota y para no depender de esa lista. Ningún diseño puede depender de superar estos límites.
- **Secretos**: ningún token, host privado ni contraseña en el repositorio, en logs ni en mensajes. Localmente, perfil de la CLI; en CI, `DATABRICKS_HOST` y `DATABRICKS_TOKEN` como GitHub Secrets. Capturas: las que pase Belén pueden venir sin tapar; antes de subirlas, trabajar sobre una copia fuera del repo (nunca commitear el original), tapar con rectángulos sólidos (no blur) correo, usuario, host, ID del workspace, enlaces y datos personales, exportar como imagen nueva sin metadatos y abrirla para revisarla.
- **Honestidad**: README y documentación sólo dan como hecho lo que se ejecutó; lo previsto se marca como previsto.
- **Una decisión con alternativas reales y costosa de revertir** merece un ADR corto (hasta 15 líneas), escrito cuando se decide y no después.

## Estructura
```
ingestion/        Extractor Python de OpenF1 (corre en GitHub Actions y localmente)
exploration/      Scripts de la exploración del Sprint 1 (no es código de producción)
src/pitwall/      Funciones de transformación reutilizables y testeables
pipelines/        Lakeflow Declarative Pipelines (Silver) y notebooks de Bronze
sql/gold/         SQL de la capa Gold y del reporte de calidad
resources/        Definición de jobs y pipelines del bundle
databricks.yml    Configuración del bundle (se crea en S2/S6)
.github/workflows CI, ingesta programada y despliegue
tests/            pytest; sin red ni Databricks reales (mocks)
docs/             brief, plan, specs/, contrato de datos, decisions/, guia/
evidence/         Capturas y salidas reales
```

## Comandos
- `python -m pytest` — tests
- `ruff check . && ruff format --check .` — lint
- `databricks bundle validate` — valida el bundle
- `python -m ingestion.run --seasons 2024 --endpoints laps --dry-run` — prueba local del extractor (cuando exista)

## Convenciones
- Python 3.11, type hints, funciones puras separadas de la entrada/salida.
- Raw: `/Volumes/pitwall/raw/landing/openf1/endpoint=X/season=YYYY/session_key=N/part-*.json.gz`; manifiesto en `/Volumes/pitwall/raw/landing/_control/manifest.jsonl`.
- OpenF1: backoff exponencial con jitter ante 429; intervalo mínimo de 2,5 s entre solicitudes; User-Agent identificable.
- Commits en español, imperativo, un cambio lógico por commit.

## Subagentes (`.claude/agents/`)
| Agente | Cuándo usarlo |
|---|---|
| `senior-data-engineer` | Al terminar un componente o ante una decisión de diseño |
| `databricks-quota-guard` | Antes de desplegar o correr jobs y pipelines |
| `data-quality-reviewer` | Al tocar ingesta, pipelines o SQL Gold |
| `study-guide-writer` | Sólo cuando Belén pide actualizar `docs/guia/index.html` |

## Forma de trabajar con Belén
- **Construir y explicar, no evaluar**: implementar la tarea y explicar cada decisión relevante en pocas líneas (qué, por qué, alternativa descartada, buena práctica). Nada de cuestionarios ni simulacros de entrevista.
- **Preguntar sólo si bloquea**: una sola pregunta, con la opción recomendada primero. Para lo demás, decidir, explicar y seguir.
- Responder en español rioplatense.
