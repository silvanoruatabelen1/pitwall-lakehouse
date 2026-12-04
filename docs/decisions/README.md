# Decisiones de arquitectura (ADR)

Cada decisión de diseño no trivial se registra con la [plantilla](ADR-000-plantilla.md): contexto, decisión, alternativas y consecuencias. Estados de la plantilla: propuesta, aceptada o reemplazada. Ninguno está aceptado todavía.

| ADR | Tema | Fecha | Estado |
|---|---|---|---|
| [ADR-000](ADR-000-plantilla.md) | Plantilla | n/a | No es una decisión |
| [ADR-001](ADR-001-exploracion-openf1.md) | Diseño de la exploración de OpenF1 (`exploration/`) | 2026-12-01 | Propuesta |
| [ADR-002](ADR-002-catalogo-pitwall.md) | Catálogo `pitwall`, esquemas por capa y volumen administrado | 2026-12-04 | Propuesta |
| [ADR-003](ADR-003-fixtures-y-licencia-de-datos.md) | Fixtures reales o sintéticas y licencia de los datos redistribuidos | 2026-12-04 | Propuesta, sin decisión (opciones A y B abiertas) |
| [ADR-004](ADR-004-entorno-reproducible-y-ci-fijado.md) | Entorno reproducible y CI con versiones fijadas | 2026-12-04 | Propuesta (borrador redactado después del hecho) |
| [ADR-005](ADR-005-extraccion-en-github-actions.md) | La extracción corre en GitHub Actions y no en Databricks | 2026-12-04 | Propuesta (borrador redactado después del hecho) |
| [ADR-006](ADR-006-clasificar-el-404-por-plantilla.md) | Distinguir "sin resultados" de "filtro inválido" con plantillas de URL | 2026-12-04 | Propuesta (borrador redactado después del hecho) |

## Decisiones del brief todavía sin ADR
El [brief](../brief.md) las lista como "a formalizar como ADR". Siguen sin ADR (conviene redactarlos cuando haya algo implementado que los respalde): Databricks Free Edition como plataforma (parcialmente cubierta por ADR-002), Delta Lake con Auto Loader y Lakeflow Declarative Pipelines (S3 y S4), Asset Bundles (S6) y raw inmutable con manifiesto de control (S2).

## Decisiones abiertas que necesitan ADR
- Licencia del código del repositorio (independiente de ADR-003).
- Autenticación del CI contra Databricks: principal de servicio o token con vencimiento (SPEC-001, sección 8).
- Corrección por combustible en la degradación (SPEC-003, sección 9).
- Inclusión de la temporada 2026 en el MVP (SPEC-000, sección 3).
