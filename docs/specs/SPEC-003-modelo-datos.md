# SPEC-003: Modelo de datos (Bronze, Silver y Gold)

**Versión:** 0.3 · **Estado:** borrador · **Relacionada con:** SPEC-000 (RF-05 a RF-10, RNF-07, RNF-08), contrato de datos

> Los nombres de campos de OpenF1 se contrastaron en S1 sobre una muestra de 10 sesiones elegidas para cubrir casos de borde (contrato de datos, sección 5); no garantizan el resto de las carreras. Lo que no se midió sigue marcado [SUPUESTO].

## 1. Principios
- Raw: archivos originales en el volumen. Bronze: una tabla Delta por endpoint, con los registros tal como llegan más linaje. Silver: una tabla por entidad con granularidad explícita, tipada y deduplicada. Gold: tablas analíticas por pregunta.
- Linaje en Bronze y Silver: `_source_file` (de `_metadata.file_path`), `_ingested_at` y `_file_modified_at` (de `_metadata.file_modification_time`); en Silver además `_processed_at`.
- Formato Delta Lake; esquemas `pitwall.bronze`, `pitwall.silver`, `pitwall.gold`.

## 2. Bronze
Una tabla por endpoint (`bronze.laps`, `bronze.stints`, …), cargada con Auto Loader (`cloudFiles`, formato JSON) en modo `availableNow`, con inferencia de tipos. Un campo nuevo se agrega como columna (`addNewColumns`: el stream falla una vez y el reintento continúa); `_rescued_data` recibe los valores cuyo tipo no coincide con el de la columna. De la ruta sólo se toma `season`; `session_key` sale del contenido. Granularidad: un registro de la API.

## 3. Silver
| Tabla | Granularidad (una fila es...) | Clave | Campos principales |
|---|---|---|---|
| `meetings` | un gran premio | `meeting_key` | year, meeting_name, circuit_short_name, country_name, date_start |
| `sessions` | una sesión | `session_key` | meeting_key, session_name, session_type, date_start, date_end |
| `drivers` | un piloto en una sesión | `session_key, driver_number` | name_acronym, full_name, team_name |
| `laps` | una vuelta registrada de un piloto en una sesión (hay filas incompletas y vueltas faltantes) | `session_key, driver_number, lap_number` | lap_duration, duration_sector_1..3, is_pit_out_lap, date_start |
| `stints` | un tramo con un juego de neumáticos | `session_key, driver_number, stint_number` | compound, lap_start, lap_end, tyre_age_at_start |
| `pit_stops` | una parada registrada | `session_key, driver_number, lap_number` | lane_duration, date; `stop_duration` opcional |
| `race_control` | un mensaje de dirección de carrera | `session_key, date, hash(message)` | category, flag, scope, lap_number |
| `weather` | una medición | `session_key, date` | air_temperature, track_temperature, rainfall (booleano: la fuente entrega 0 o 1) |

Cada tabla Silver tiene su par `*_quarantine` con los registros que violan expectativas bloqueantes y la columna `_failed_rules`. La tabla `pit_stops` sale del endpoint `pit`. La clave de `race_control` usa `message_hash = sha2(message, 256)` y conserva `message`. `drivers` no guarda `country_code` (obsoleto). `stints` agrega `overlaps_previous_stint` (DQ-05). `dq_pit_coverage` (DQ-07) y `dq_extractions` (filas de Bronze de extracciones reemplazadas) son vistas de control, no entidades.

Notas de S1 sobre `pit_stops`: `pit_duration` figura como obsoleto en la documentación de OpenF1 y en la muestra fue igual a `lane_duration` en 404 de 404 paradas, por eso no se guarda; `stop_duration` es nulo en el 65,84 % de las paradas y no se usa para métricas. `pit` no cubre todas las carreras: hay una carrera de 2023 sin filas pese a tener 65 vueltas de salida registradas.

## 4. Gold
| Tabla | Granularidad | Responde | Definición resumida |
|---|---|---|---|
| `fct_pit_loss` | una parada de un piloto | P1 | Vuelta de entrada + vuelta de salida menos dos veces la mediana de vueltas limpias del piloto en los stints adyacentes. La vuelta de salida se identifica con `is_pit_out_lap` (cae en L+1 de la vuelta L de `pit` en 395 de 404 paradas medidas; "entrada = L" es una inferencia). Se excluyen los pasos bajo bandera roja (intervalo tomado de `race_control`) y se marcan los de más de 60 s (37 en la muestra, 3 sin bandera roja). Si una carrera no tiene filas en `pit`, se informa la cobertura y se evalúa derivar las paradas de `stints` y `laps` [propuesta, no implementada] |
| `fct_clean_laps` | una vuelta limpia | P2 | Vueltas válidas, sin entrada ni salida de boxes, fuera de auto de seguridad o virtual (reglas por mensaje de `race_control`, sección 9), con edad de neumático |
| `agg_degradation` | compuesto × circuito × temporada | P2 | Pendiente de tiempo de vuelta ~ edad del neumático, con corrección por combustible [SUPUESTO: definir en ADR; los endpoints del alcance no traen carga de combustible] |
| `fct_undercut` | un intento de undercut | P3 | Par de pilotos a menos de N segundos donde uno para primero; resultado tras la parada del segundo [Recortable] |
| `dim_circuit` | un circuito | todas | Atributos del circuito |

## 5. Diagrama entidad-relación (Silver)
```mermaid
erDiagram
  MEETINGS ||--o{ SESSIONS : contiene
  SESSIONS ||--o{ DRIVERS : participa
  SESSIONS ||--o{ RACE_CONTROL : registra
  SESSIONS ||--o{ WEATHER : mide
  DRIVERS ||--o{ LAPS : completa
  DRIVERS ||--o{ STINTS : usa
  DRIVERS ||--o{ PIT_STOPS : realiza
  STINTS ||--o{ LAPS : "agrupa por rango de vueltas"
  MEETINGS { int meeting_key PK  int year  string circuit_short_name }
  SESSIONS { int session_key PK  int meeting_key FK  string session_type }
  DRIVERS { int session_key PK  int driver_number PK  string team_name }
  LAPS { int session_key PK  int driver_number PK  int lap_number PK  double lap_duration  boolean is_pit_out_lap }
  STINTS { int session_key PK  int driver_number PK  int stint_number PK  string compound  int lap_start  int lap_end }
  PIT_STOPS { int session_key PK  int driver_number PK  int lap_number PK  double lane_duration }
```

## 6. Expectativas de calidad
| Id | Regla | Acción en Lakeflow |
|---|---|---|
| DQ-01 | Claves no nulas | Bloqueante: a cuarentena |
| DQ-02 | Clave única tras deduplicar | Deduplicación por clave quedándose con el registro del archivo más reciente: `_file_modified_at` y, ante empate, `_source_file`. Dentro del archivo más reciente: las copias idénticas se colapsan en una y se cuentan; si difieren, todas van a cuarentena (no hay forma objetiva de elegir) |
| DQ-03 | `lap_duration` nulo o fuera de rango plausible (menor a 60 s o mayor a 200 s; umbral global provisional, el perfil por circuito está en el contrato) | Advertencia: se conserva en Silver y se excluye de vueltas limpias |
| DQ-04 | `compound` en SOFT, MEDIUM, HARD, INTERMEDIATE, WET | Advertencia |
| DQ-05 | Rangos de stints sin solapamiento por piloto | Advertencia, tres expectativas: sin solapamiento, límites no nulos y rango no vacío (un stint con `lap_end < lap_start` no solapa, pero se cuenta) |
| DQ-06 | Integridad referencial: toda vuelta tiene piloto y sesión (la clave existe en la extracción de `drivers` y `sessions`, aunque esa fila esté en cuarentena) | Bloqueante: a cuarentena |
| DQ-07 | Cobertura de `pit` por carrera: sesión con vueltas de salida registradas y sin filas en `pit` [agregada en 0.2; en el contrato de datos figura como DQ-10, ver la pregunta de la sección 9] | Advertencia (vista `dq_pit_coverage`) |

**Tolerancia de cuarentena.** Si las reglas bloqueantes (DQ-01, DQ-02 y DQ-06) mandan a cuarentena más del 1 % de las filas de la última extracción de una tabla, la actualización falla (`expect_or_fail` sobre `checked_<tabla>`): esa tabla Silver y su cuarentena no se refrescan y conservan su último estado bueno, y el job se detiene antes de Gold (SPEC-002 §5). Las advertencias (DQ-03, DQ-04, DQ-05 y DQ-07) no cuentan. El umbral es `QUARANTINE_TOLERANCE` en `src/pitwall/silver.py`.

## 7. Carga
- Bronze: Auto Loader con checkpoint; cada archivo se procesa una sola vez.
- Silver: Lakeflow Declarative Pipelines con vistas materializadas, sin AUTO CDC ni `MERGE` ([ADR-004](../decisions/ADR-004-silver-con-vistas-materializadas.md)). Orden de las etapas: última extracción, validación y deduplicación. Cuando un par se extrajo más de una vez (`force`, un catálogo que cambió o una reescritura después de una falla), Silver toma sólo la última extracción de cada (sesión, endpoint), o (temporada, catálogo), antes de validar, para no conservar filas que la fuente borró; una extracción es el directorio del archivo (temporada y `session_key` de la ruta, no del contenido). El orden es por `_file_modified_at` y después por `_source_file`, que sólo desempata de forma determinista; no se usa `_ingested_at`, que es la hora de carga y puede empatar al recargar Bronze [diseñado, no medido].
- **Límite:** una re-extracción que devuelve 0 filas no deja archivo (SPEC-001), así que Silver no la ve y conserva las filas de la extracción anterior. El manifiesto de 2024 y 2025 no tiene ningún caso (0 `EMPTY` y 0 `SUCCEEDED` con `record_count` 0) [límite conocido, sin resolver].
- Gold: recálculo completo con `CREATE OR REPLACE TABLE` mientras el volumen lo permita [SUPUESTO: decenas de MB; el contrato mide el volumen sobre la muestra].

## 8. Criterios de aceptación
- **CA-01:** todas las tablas Silver existen y respetan su clave única (consulta de duplicados en `evidence/`).
- **CA-02:** las métricas de expectativas de cada corrida quedan visibles y resumidas en el reporte de calidad.
- **CA-03:** `fct_pit_loss` coincide en orden de magnitud con valores públicos para dos circuitos, con comparación documentada y la cobertura de `pit` informada por carrera.
- **CA-04:** `agg_degradation` informa pendiente, cantidad de vueltas y dispersión por compuesto.
- **CA-05:** toda fila de Bronze y Silver tiene linaje completo.
- **CA-06:** una segunda corrida sin archivos nuevos no modifica conteos (RNF-01).

## 9. Supuestos y preguntas abiertas
- [VERIFICADO EN LA MUESTRA] Nombres y tipos de campos de OpenF1, con las correcciones de la sección 3.
- [RESUELTO PARCIALMENTE] Períodos de auto de seguridad: en `race_control` el auto de seguridad virtual aparece con dos vocabularios distintos y hay períodos sin cierre; se resuelven con reglas por mensaje, a implementar y testear en S5.
- [PREGUNTA] Corrección por combustible: valor fijo o estimado. Registrar en ADR.
- [PREGUNTA] Alternativa para carreras sin filas en `pit`: derivar paradas de `stints` y `laps`.
- [PREGUNTA] Numeración de las expectativas: la cobertura de `pit` es DQ-07 en esta SPEC y DQ-10 en el contrato de datos. La SPEC manda, pero antes de renumerar hay que comparar las reglas DQ-07 a DQ-10 del contrato con esta tabla, porque el contrato puede tener reglas que la SPEC no recoge. Hasta reconciliar, las reglas se citan por su descripción además de por su id.

## 10. Historial
| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 29/11/2026 | Borrador inicial (versión Databricks) |
| 0.2 | 04/12/2026 | Incorpora hallazgos de S1 medidos el 01/12/2026 sobre 10 sesiones: `lane_duration` en lugar de `pit_duration` (H6); definición de salida de boxes y pasos largos o bajo bandera roja (H7, H9); cobertura de `pit` y DQ-07 (H8); reglas del auto de seguridad virtual (H10); granularidad de `laps` como vuelta registrada (H11); `rainfall` booleano (H12); reemplazo por la última extracción con `force` (H14) |
| 0.3 | 04/12/2026 | Se registra la discrepancia de numeración entre DQ-07 de la SPEC y DQ-10 del contrato y se agrega la pregunta para reconciliarlas; sin cambios de comportamiento |
