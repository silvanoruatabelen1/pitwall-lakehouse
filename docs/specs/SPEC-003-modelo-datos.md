# SPEC-003: Modelo de datos (Bronze, Silver y Gold)

**Versión:** 0.1 · **Estado:** borrador · **Relacionada con:** SPEC-000 (RF-05 a RF-10, RNF-07, RNF-08), contrato de datos

> Los nombres de campos de OpenF1 son [SUPUESTOS] basados en la documentación pública y se confirman en S1 perfilando una carrera real.

## 1. Principios
- Raw: archivos originales en el volumen. Bronze: una tabla Delta por endpoint, con los registros tal como llegan más linaje. Silver: una tabla por entidad con granularidad explícita, tipada y deduplicada. Gold: tablas analíticas por pregunta.
- Linaje en Bronze y Silver: `_source_file` (de `_metadata.file_path`), `_ingested_at`; en Silver además `_processed_at`.
- Formato Delta Lake; esquemas `pitwall.bronze`, `pitwall.silver`, `pitwall.gold`.

## 2. Bronze
Una tabla por endpoint (`bronze.laps`, `bronze.stints`, …), cargada con Auto Loader (`cloudFiles`, formato JSON) en modo `availableNow`, con inferencia de esquema y columna de rescate (`_rescued_data`) para campos inesperados. Granularidad: un registro de la API.

## 3. Silver
| Tabla | Granularidad (una fila es...) | Clave | Campos principales [SUPUESTO] |
|---|---|---|---|
| `meetings` | un gran premio | `meeting_key` | year, meeting_name, circuit_short_name, country_name, date_start |
| `sessions` | una sesión | `session_key` | meeting_key, session_name, session_type, date_start, date_end |
| `drivers` | un piloto en una sesión | `session_key, driver_number` | name_acronym, full_name, team_name |
| `laps` | una vuelta de un piloto en una sesión | `session_key, driver_number, lap_number` | lap_duration, duration_sector_1..3, is_pit_out_lap, date_start |
| `stints` | un tramo con un juego de neumáticos | `session_key, driver_number, stint_number` | compound, lap_start, lap_end, tyre_age_at_start |
| `pit_stops` | una parada | `session_key, driver_number, lap_number` | pit_duration, date |
| `race_control` | un mensaje de dirección de carrera | `session_key, date, hash(message)` | category, flag, scope, lap_number |
| `weather` | una medición | `session_key, date` | air_temperature, track_temperature, rainfall |

Cada tabla Silver tiene su par `*_quarantine` con los registros que violan expectativas bloqueantes y la columna `_failed_rules`.

## 4. Gold
| Tabla | Granularidad | Responde | Definición resumida |
|---|---|---|---|
| `fct_pit_loss` | una parada de un piloto | P1 | Vuelta de entrada + vuelta de salida menos dos veces la mediana de vueltas limpias del piloto en los stints adyacentes |
| `fct_clean_laps` | una vuelta limpia | P2 | Vueltas válidas, sin entrada ni salida de boxes, fuera de auto de seguridad o bandera virtual, con edad de neumático |
| `agg_degradation` | compuesto × circuito × temporada | P2 | Pendiente de tiempo de vuelta ~ edad del neumático, con corrección por combustible [SUPUESTO: definir en ADR] |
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
  PIT_STOPS { int session_key PK  int driver_number PK  int lap_number PK  double pit_duration }
```

## 6. Expectativas de calidad
| Id | Regla | Acción en Lakeflow |
|---|---|---|
| DQ-01 | Claves no nulas | Bloqueante: a cuarentena |
| DQ-02 | Clave única tras deduplicar | Deduplicación por clave quedándose con el registro más reciente (`_ingested_at`) |
| DQ-03 | `lap_duration` nulo o fuera de rango plausible (menor a 60 s o mayor a 200 s) | Advertencia: se conserva en Silver y se excluye de vueltas limpias |
| DQ-04 | `compound` en SOFT, MEDIUM, HARD, INTERMEDIATE, WET | Advertencia |
| DQ-05 | Rangos de stints sin solapamiento por piloto | Advertencia (consulta de control) |
| DQ-06 | Integridad referencial: toda vuelta tiene piloto y sesión | Bloqueante: a cuarentena |

## 7. Carga
- Bronze: Auto Loader con checkpoint; cada archivo se procesa una sola vez.
- Silver: Lakeflow Declarative Pipelines con deduplicación por clave (AUTO CDC / `MERGE` según convenga, decidir en ADR).
- Gold: recálculo completo con `CREATE OR REPLACE TABLE` mientras el volumen lo permita [SUPUESTO: decenas de MB].

## 8. Criterios de aceptación
- **CA-01:** todas las tablas Silver existen y respetan su clave única (consulta de duplicados en `evidence/`).
- **CA-02:** las métricas de expectativas de cada corrida quedan visibles y resumidas en el reporte de calidad.
- **CA-03:** `fct_pit_loss` coincide en orden de magnitud con valores públicos para dos circuitos, con comparación documentada.
- **CA-04:** `agg_degradation` informa pendiente, cantidad de vueltas y dispersión por compuesto.
- **CA-05:** toda fila de Bronze y Silver tiene linaje completo.
- **CA-06:** una segunda corrida sin archivos nuevos no modifica conteos (RNF-01).

## 9. Supuestos y preguntas abiertas
- [SUPUESTO] Nombres y tipos de campos de OpenF1.
- [PREGUNTA] Identificación de períodos de auto de seguridad: mensajes de race_control o estado de pista.
- [PREGUNTA] Corrección por combustible: valor fijo o estimado. Registrar en ADR.

## 10. Historial
| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 29/11/2026 | Borrador inicial (versión Databricks) |
