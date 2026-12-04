# Pit Wall Lakehouse — guía para Claude Code

## Propósito
Lakehouse en Databricks Free Edition con datos públicos de F1 (OpenF1, 2023+) para estimar pérdida en boxes, degradación de neumáticos y efectividad del undercut. Proyecto de portfolio de Belén: el código tiene que ser legible, testeado y explicable en una entrevista. Contexto en `docs/brief.md`, plan en `docs/plan_por_sprints.md`, especificaciones en `docs/specs/`.

## Reglas no negociables
- **Desarrollo guiado por especificaciones**: ningún componente se implementa sin su SPEC en `docs/specs/`. Antes de codificar, leer la SPEC y citar los criterios de aceptación (CA) que se cubren. Cada test referencia el CA que verifica. Si la implementación revela un error en la SPEC, se actualiza la SPEC en el mismo commit, con una línea en su historial; código y SPEC nunca divergen. Los `[SUPUESTO]` se confirman con evidencia antes de marcar una SPEC como confirmada.
- **Todo como código**: jobs y pipelines se definen con Databricks Asset Bundles (`databricks.yml` y `resources/`). Nada se crea a mano en la interfaz, salvo la configuración inicial del catálogo, documentada en un ADR.
- **Antes de `databricks bundle deploy` o `run`**: ejecutar `databricks bundle validate`, explicar qué recursos se crean o modifican y esperar confirmación explícita. Nunca ejecutar `bundle destroy` sin confirmación.
- **Límites de Free Edition**: sólo serverless; acceso saliente limitado a una lista de dominios no publicada (el acceso a `api.openf1.org` desde serverless está verificado: HTTP 200, una vez, el 01/12/2026). La extracción de OpenF1 corre en GitHub Actions, no en Databricks, por la cuota diaria de serverless (esperar el límite de tasa consumiría cómputo) y para no depender de esa lista, no porque el acceso esté bloqueado; un SQL warehouse 2X-Small; máximo 5 tareas de jobs concurrentes; una pipeline activa por tipo; cuota diaria. Ningún diseño puede depender de superarlos.
- **Secretos**: ningún token, host privado ni contraseña en el repositorio, en logs ni en mensajes. Localmente, perfil de la CLI; en CI, `DATABRICKS_HOST` y `DATABRICKS_TOKEN` como GitHub Secrets.
- **Honestidad**: no escribir en README ni docs resultados que no se ejecutaron. Lo previsto se marca como previsto.

## Estructura
```
ingestion/        Extractor Python de OpenF1 (corre en GitHub Actions y localmente)
src/pitwall/      Funciones de transformación reutilizables y testeables
pipelines/        Lakeflow Declarative Pipelines (Silver) y notebooks de Bronze
sql/gold/         SQL de la capa Gold y del reporte de calidad
resources/        Definición de jobs y pipelines del bundle
databricks.yml    Configuración del bundle (se crea en S2/S6)
.github/workflows CI, ingesta programada y despliegue
tests/            pytest; sin red ni Databricks reales (mocks)
docs/             brief, plan, specs/, contrato de datos, decisions/ (ADR), guia/
evidence/         Salidas reales: capturas, conteos, resultados exportados
```

## Comandos
- `python -m pytest` — tests
- `ruff check . && ruff format --check .` — lint
- `databricks bundle validate` — valida el bundle
- `python -m ingestion.run --seasons 2024 --endpoints laps --dry-run` — prueba local del extractor (cuando exista)

## Convenciones
- Python 3.11, type hints, funciones puras separadas de la entrada/salida.
- Raw: `/Volumes/pitwall/raw/landing/openf1/endpoint=X/season=YYYY/session_key=N/part-*.json.gz`; manifiesto en `/Volumes/pitwall/raw/landing/_control/manifest.jsonl`.
- OpenF1: backoff exponencial con jitter ante 429; intervalo mínimo entre solicitudes; User-Agent identificable.
- Commits en español, imperativo, un cambio lógico por commit.
- Cada decisión de diseño no trivial va a un ADR en `docs/decisions/`.

## Subagentes disponibles (`.claude/agents/`)
| Agente | Rol | Cuándo usarlo |
|---|---|---|
| `senior-data-engineer` | Mentor y tech lead | Al terminar cada componente o ante una decisión de diseño |
| `data-platform-architect` | Arquitecto de plataformas | Antes de incorporar un servicio o patrón nuevo |
| `databricks-quota-guard` | Verificador de cuotas y eficiencia | Antes de desplegar o correr jobs y pipelines |
| `bundle-reviewer` | Verificador de despliegue y seguridad | Después de modificar bundles o workflows |
| `data-quality-reviewer` | Verificador analítico | Al tocar ingesta, pipelines o SQL Gold |
| `docs-evidence` | Verificador de documentación | Al cerrar cada sesión |
| `interview-coach` | Entrenador de entrevistas | Sólo si Belén lo pide explícitamente |
| `study-guide-writer` | Autor de la guía de estudio | Al cerrar cada sprint o al usar algo nuevo |

**Rutina de cierre de cada sprint:** `docs-evidence` → `study-guide-writer`.

## Guía de estudio
`docs/guia/index.html` es el cuaderno didáctico del proyecto: una ficha por servicio o concepto. Sólo se editan los arreglos de datos del script.

## Forma de trabajar con Belén
- **Construir y explicar, no evaluar**: implementar la tarea y explicar cada decisión relevante en pocas líneas (qué, por qué, alternativa descartada, buena práctica). Nada de cuestionarios, preguntas de repaso ni simulacros de entrevista.
- **Preguntas sólo si bloquean**: preguntar únicamente cuando una decisión sea de Belén y no se resuelva con la SPEC o un default razonable; una sola pregunta, con la opción recomendada primero y su justificación. Para lo demás, decidir, explicar y seguir.
- **Cierre de sesión**: resumen breve de decisiones y conceptos nuevos para la guía. Las preguntas de entrevista viven sólo en `docs/guia/index.html`.
- Responder en español rioplatense.
