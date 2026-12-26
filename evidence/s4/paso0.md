# Paso 0 de S4: Bronze antes de Silver

## 1. Esquemas, fechas y rainfall

**drivers**: `broadcast_name` string, `country_code` string, `driver_number` bigint, `first_name` string, `full_name` string, `headshot_url` string, `last_name` string, `meeting_key` bigint, `name_acronym` string, `session_key` bigint, `team_colour` string, `team_name` string, `season` int, `_rescued_data` string, `_source_file` string, `_ingested_at` timestamp, `_file_modified_at` timestamp

**laps**: `date_start` string, `driver_number` bigint, `duration_sector_1` double, `duration_sector_2` double, `duration_sector_3` double, `i1_speed` bigint, `i2_speed` bigint, `is_pit_out_lap` boolean, `lap_duration` double, `lap_number` bigint, `meeting_key` bigint, `segments_sector_1` array<bigint>, `segments_sector_2` array<bigint>, `segments_sector_3` array<bigint>, `session_key` bigint, `st_speed` bigint, `season` int, `_rescued_data` string, `_source_file` string, `_ingested_at` timestamp, `_file_modified_at` timestamp

**meetings**: `circuit_image` string, `circuit_info_url` string, `circuit_key` bigint, `circuit_short_name` string, `circuit_type` string, `country_code` string, `country_flag` string, `country_key` bigint, `country_name` string, `date_end` string, `date_start` string, `gmt_offset` string, `is_cancelled` boolean, `location` string, `meeting_key` bigint, `meeting_name` string, `meeting_official_name` string, `year` bigint, `season` int, `_rescued_data` string, `_source_file` string, `_ingested_at` timestamp, `_file_modified_at` timestamp

**pit**: `date` string, `driver_number` bigint, `lane_duration` double, `lap_number` bigint, `meeting_key` bigint, `pit_duration` double, `session_key` bigint, `stop_duration` double, `season` int, `_rescued_data` string, `_source_file` string, `_ingested_at` timestamp, `_file_modified_at` timestamp

**race_control**: `category` string, `date` string, `driver_number` bigint, `flag` string, `lap_number` bigint, `meeting_key` bigint, `message` string, `qualifying_phase` string, `scope` string, `sector` bigint, `session_key` bigint, `season` int, `_rescued_data` string, `_source_file` string, `_ingested_at` timestamp, `_file_modified_at` timestamp

**sessions**: `circuit_key` bigint, `circuit_short_name` string, `country_code` string, `country_key` bigint, `country_name` string, `date_end` string, `date_start` string, `gmt_offset` string, `is_cancelled` boolean, `location` string, `meeting_key` bigint, `session_key` bigint, `session_name` string, `session_type` string, `year` bigint, `season` int, `_rescued_data` string, `_source_file` string, `_ingested_at` timestamp, `_file_modified_at` timestamp

**stints**: `compound` string, `driver_number` bigint, `lap_end` bigint, `lap_start` bigint, `meeting_key` bigint, `session_key` bigint, `stint_number` bigint, `tyre_age_at_start` bigint, `season` int, `_rescued_data` string, `_source_file` string, `_ingested_at` timestamp, `_file_modified_at` timestamp

**weather**: `air_temperature` double, `date` string, `humidity` double, `meeting_key` bigint, `pressure` double, `rainfall` bigint, `session_key` bigint, `track_temperature` double, `wind_direction` bigint, `wind_speed` double, `season` int, `_rescued_data` string, `_source_file` string, `_ingested_at` timestamp, `_file_modified_at` timestamp

### Fechas que no parsean a timestamp

| tabla | columna | tipo | no_nulas | no_parsean | sin_offset |
|---|---|---|---|---|---|
| meetings | date_start | string | 50 | 0 | 0 |
| meetings | date_end | string | 50 | 0 | 0 |
| sessions | date_start | string | 48 | 0 | 0 |
| sessions | date_end | string | 48 | 0 | 0 |
| laps | date_start | string | 52861 | 0 | 0 |
| pit | date | string | 1646 | 0 | 0 |
| race_control | date | string | 4390 | 0 | 0 |
| weather | date | string | 7450 | 0 | 0 |

### Valores de weather.rainfall

| tipo | rainfall | filas |
|---|---|---|
| bigint | 0 | 7049 |
| bigint | 1 | 401 |

## 2. Nulos en las columnas de clave

Sólo se muestran las columnas con algún nulo (más `filas`).

| tabla | filas |
|---|---|
| meetings | 50 |
| sessions | 48 |
| drivers | 958 |
| laps | 52894 |
| stints | 2627 |
| pit | 1646 |
| race_control | 4390 |
| weather | 7450 |

## 3. Claves repetidas

Claves no nulas. «Dentro de un archivo»: la clave aparece más de una vez en un mismo `_source_file`. «Entre archivos»: aparece en más de un archivo. «Antes» = todo Bronze; «después» = sólo la última extracción de cada (temporada, sesión), regla de SPEC-003 §7.

| tabla | momento | claves | claves_repetidas_en_archivo | filas_sobrantes_en_archivo | claves_en_varios_archivos | archivos_sobrantes |
|---|---|---|---|---|---|---|
| meetings | antes | 50 | 0 | 0 | 0 | 0 |
| meetings | después | 50 | 0 | 0 | 0 | 0 |
| sessions | antes | 48 | 0 | 0 | 0 | 0 |
| sessions | después | 48 | 0 | 0 | 0 | 0 |
| drivers | antes | 958 | 0 | 0 | 0 | 0 |
| drivers | después | 958 | 0 | 0 | 0 | 0 |
| laps | antes | 52894 | 0 | 0 | 0 | 0 |
| laps | después | 52894 | 0 | 0 | 0 | 0 |
| stints | antes | 2627 | 0 | 0 | 0 | 0 |
| stints | después | 2627 | 0 | 0 | 0 | 0 |
| pit | antes | 1646 | 0 | 0 | 0 | 0 |
| pit | después | 1646 | 0 | 0 | 0 | 0 |
| race_control | antes | 4390 | 0 | 0 | 0 | 0 |
| race_control | después | 4390 | 0 | 0 | 0 | 0 |
| weather | antes | 7450 | 0 | 0 | 0 | 0 |
| weather | después | 7450 | 0 | 0 | 0 | 0 |

### Claves con la fecha parseada (¿textos distintos del mismo instante?)

| tabla | repetidas_texto | repetidas_ts |
|---|---|---|
| race_control | 0 | 0 |
| weather | 0 | 0 |

### race_control: filas repetidas completas (antes de la regla de última extracción)

Claves repetidas: 0. Hasta 30 filas, ordenadas por clave:

_(sin filas)_

### pit: filas repetidas completas (antes de la regla de última extracción)

Claves repetidas: 0. Hasta 30 filas, ordenadas por clave:

_(sin filas)_

## 4. sessions: session_name e is_cancelled

| session_name | session_type | is_cancelled | filas | sesiones |
|---|---|---|---|---|
| Race | Race | false | 48 | 48 |

## 5. Reglas de calidad sobre la última extracción

### DQ-03: laps.lap_duration nulo o fuera de 60-200 s

| vueltas | nulas | menores_a_60 | mayores_a_200 | en_rango |
|---|---|---|---|---|
| 52894 | 140 | 0 | 46 | 52708 |

### DQ-04: stints.compound (todos los valores)

| compound | en_el_conjunto | filas |
|---|---|---|
| MEDIUM | true | 1038 |
| HARD | true | 958 |
| SOFT | true | 371 |
| INTERMEDIATE | true | 251 |
| WET | true | 7 |
| UNKNOWN | false | 2 |

### DQ-05: stints, nulos y solapamientos de lap_start/lap_end por piloto

| stints | lap_start_nulo | lap_end_nulo | fin_antes_del_inicio |
|---|---|---|---|
| 2627 | 0 | 0 | 25 |

| pares_solapados | pilotos_afectados | sesiones_afectadas |
|---|---|---|
| 1 | 1 | 1 |

### DQ-06: huérfanos (claves no nulas sin sesión o sin piloto en su tabla de referencia)

| tabla | filas | sin_sesion | sin_piloto | huerfanas |
|---|---|---|---|---|
| laps | 52894 | 0 | 0 | 0 |
| stints | 2627 | 0 | 0 | 0 |
| pit | 1646 | 0 | 0 | 0 |

Sesiones con huérfanas (hasta 15):

_(sin filas)_

### DQ-07: sesiones con vueltas de salida de boxes y sin filas en pit

_(sin filas)_

## 6. Manifiesto

Líneas: 292. Por estado: {'SUCCEEDED': 292}

### Líneas EMPTY: 0

_(sin filas)_

### Líneas SUCCEEDED con record_count 0: 0

_(sin filas)_

Pares cuya extracción posterior quedó en 0 filas habiendo tenido filas antes (Silver conservaría las viejas): 0

### Última extracción: manifiesto frente a Bronze

| caso | pares |
|---|---|
| drivers: coincide | 48 |
| laps: coincide | 48 |
| meetings: coincide | 2 |
| pit: coincide | 48 |
| race_control: coincide | 48 |
| sessions: coincide | 2 |
| stints: coincide | 48 |
| weather: coincide | 48 |

_(sin filas)_

