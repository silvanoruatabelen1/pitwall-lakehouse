# SPEC-000: Sistema Pit Wall Lakehouse

**Versión:** 0.2 · **Estado:** borrador · **Fecha:** 04/12/2026

## 1. Propósito
Proveer datos confiables y reproducibles de carreras de Fórmula 1 (2023 en adelante, fuente OpenF1) para responder: pérdida de tiempo en boxes por circuito (P1), degradación de neumáticos por compuesto y circuito (P2) y condiciones de éxito del undercut (P3). Detalle en `docs/brief.md`.

## 2. Actores
| Actor | Interés |
|---|---|
| Analista de estrategia (usuario modelo) | Consultar métricas Gold con SQL |
| Ingeniera de datos (Belén) | Operar, reprocesar y extender el pipeline |
| Revisor técnico / entrevistador | Reproducir el proyecto y evaluar decisiones |
| OpenF1 (sistema externo) | Fuente con límite de tasa y sin SLA |

## 3. Alcance
**Incluye:** carreras principales (`session_name = 'Race'`, no canceladas; las carreras sprint se excluyen del MVP porque OpenF1 también les asigna `session_type = 'Race'`) de 2023 a 2025 como backfill (70 sesiones medidas en S1); la temporada 2026 se carga como incremento para validar la ingesta programada [DECISIÓN PENDIENTE DE CONFIRMAR: es la recomendación de S1; si se descarta, el MVP queda en 2023–2025 con temporadas como parámetro]; endpoints meetings, sessions, drivers, laps, stints, pit, race_control, weather; capas raw, Bronze, Silver y Gold en Databricks; orquestación programada; despliegue con Asset Bundles; CI en GitHub Actions.
**Excluye (MVP):** car_data, prácticas y clasificación, carreras sprint, streaming en vivo, ML, tableros complejos. Snowflake es un módulo opcional posterior.
**Por qué se excluyen las sprints (`session_name = 'Sprint'`):** son más cortas y su estrategia de paradas no es comparable con la de una carrera.
Mezclarlas con las carreras obligaría a filtrarlas en cada métrica de pérdida en boxes, degradación y undercut.

## 4. Requerimientos funcionales
| Id | Requerimiento |
|---|---|
| RF-01 | Descubrir automáticamente las sesiones de carrera disponibles en el rango de temporadas configurado. |
| RF-02 | Extraer cada endpoint de cada sesión y guardarlo sin modificar en el volumen de Unity Catalog, comprimido y particionado. |
| RF-03 | Registrar cada extracción (sesión, endpoint, estado, registros, hash, fecha) en un manifiesto de control. |
| RF-04 | Omitir extracciones ya registradas como exitosas, salvo reproceso forzado explícito. |
| RF-05 | Cargar incrementalmente el raw a tablas Bronze Delta con columnas de linaje, procesando cada archivo una sola vez. |
| RF-06 | Transformar Bronze a tablas Silver tipadas y deduplicadas mediante Lakeflow Declarative Pipelines. |
| RF-07 | Aplicar expectativas de calidad y desviar a cuarentena los registros que no cumplen, con el motivo. |
| RF-08 | Calcular en Gold la pérdida en boxes por circuito y piloto (P1). |
| RF-09 | Calcular en Gold vueltas limpias y pendiente de degradación por compuesto y circuito (P2). |
| RF-10 | Identificar pares de pilotos en undercut y su resultado (P3). [Recortable] |
| RF-11 | Notificar por correo cualquier ejecución fallida. |
| RF-12 | Permitir reprocesar una temporada, un meeting o una sesión sin afectar al resto. |

## 5. Requerimientos no funcionales
| Id | Categoría | Requerimiento | Cómo se verifica |
|---|---|---|---|
| RNF-01 | Idempotencia | Ejecutar dos veces el pipeline sobre la misma entrada no cambia conteos de Silver ni de Gold. | Test de reejecución + conteos en `evidence/` |
| RNF-02 | Reproducibilidad | Jobs y pipelines definidos en Asset Bundles; el único paso manual es la creación inicial del catálogo, documentada. | `databricks bundle validate` en CI; revisión del repo |
| RNF-03 | Costo y cuota | Costo monetario cero; las corridas entran en los límites de Free Edition (5 tareas concurrentes, una pipeline por tipo, warehouse 2X-Small, cuota diaria). | Revisión `databricks-quota-guard`; corridas sin cortes por cuota |
| RNF-04 | Seguridad | Ningún secreto en el repositorio; tokens en GitHub Secrets con expiración; permisos mínimos sobre catálogo y volumen. | Revisión manual; búsqueda de secretos en CI |
| RNF-05 | Respeto de la fuente | Nunca superar el límite de tasa de OpenF1; User-Agent identificable. | Logs del extractor |
| RNF-06 | Observabilidad | Cada corrida deja logs con sesión, endpoint, registros y duración; métricas de expectativas por corrida; fallas notifican. | Logs de Actions, historial del Job, event log de la pipeline |
| RNF-07 | Trazabilidad | Toda fila de Bronze y Silver se puede rastrear hasta el archivo de origen. | Columnas de linaje |
| RNF-08 | Calidad | Cada regla del contrato tiene implementación y test; la cuarentena se reporta por motivo. | Tests + reporte de calidad |
| RNF-09 | Mantenibilidad | Lógica de negocio en funciones puras testeables; decisiones en ADR. | Tests de transformación |
| RNF-10 | Honestidad | README y documentación sólo afirman resultados con evidencia enlazada. | Revisión manual al cerrar cada bloque |

## 6. Restricciones
Databricks Free Edition (uso no comercial, sólo serverless, acceso saliente a una lista de dominios no publicada; el acceso a OpenF1 desde serverless se verificó el 01/12/2026 con una solicitud en un workspace). Fuente sin SLA. Dedicación de 6–10 horas semanales.
Licencia de la fuente: el archivo `LICENSE` del repositorio de OpenF1 es CC BY-NC-SA 4.0 (verificado el 04/12/2026); el texto no aclara de forma expresa si alcanza a los datos que sirve la API. El proyecto es estrictamente no comercial y cita la fuente; el tratamiento de datos redistribuidos (fixtures, resultados publicados) se define en un ADR.

## 7. Componentes y especificaciones
| Componente | Especificación | Requerimientos |
|---|---|---|
| Ingesta | SPEC-001 | RF-01 a RF-04, RNF-05 |
| Orquestación | SPEC-002 | RF-11, RF-12, RNF-06 |
| Modelo de datos | SPEC-003 | RF-05 a RF-10, RNF-07, RNF-08 |
| Despliegue y CI | ADR + bundles | RNF-02 a RNF-04 |

## 8. Criterios de aceptación del sistema
- **CA-S1:** un tercero clona el repositorio, sigue el README y obtiene las tablas Gold en su propio workspace.
- **CA-S2:** P1 y P2 (y P3 si no se recorta) tienen resultados reproducibles desde SQL versionado, validados contra al menos dos carreras conocidas.
- **CA-S3:** el sistema corre de punta a punta sin intervención manual desde GitHub Actions.
- **CA-S4:** todos los RNF tienen evidencia en `evidence/` o en CI.

## 9. Historial
| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 29/11/2026 | Borrador inicial (versión Databricks) |
| 0.2 | 04/12/2026 | Alcance por `session_name` con sprints excluidas (H3); 2026 como carga incremental, pendiente de confirmar (H4); acceso saliente verificado (H13); licencia de la fuente (LICENSE de OpenF1). Hallazgos medidos el 01/12/2026 sobre 10 sesiones |
