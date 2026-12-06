# T4. Perfil por endpoint

Generado por `python -m exploration.run_s1`. Datos: [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0.

`meetings` y `sessions` se perfilan sobre las temporadas completas; el resto, sobre las sesiones de la muestra.

| Endpoint | Filas | Clave candidata | Claves nulas | Duplicados | No documentados | Documentados ausentes | De SPEC-003 ausentes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| meetings | 101 | meeting_key | 0 | 0 | — | — | — |
| sessions | 495 | session_key | 0 | 0 | — | — | — |
| drivers | 204 | session_key, driver_number | 0 | 0 | — | — | — |
| laps | 9926 | session_key, driver_number, lap_number | 0 | 0 | — | — | — |
| stints | 681 | session_key, driver_number, stint_number | 0 | 0 | — | — | — |
| pit | 404 | session_key, driver_number, lap_number | 0 | 0 | — | — | — |
| race_control | 1023 | session_key, date, message | 0 | 0 | — | — | — |
| weather | 1659 | session_key, date | 0 | 0 | — | — | — |

## Duplicados por temporada

| Año | Endpoint | Filas | Duplicados |
| --- | --- | --- | --- |
| 2023 | meetings | 24 | 0 |
| 2023 | sessions | 118 | 0 |
| 2024 | meetings | 25 | 0 |
| 2024 | sessions | 123 | 0 |
| 2025 | meetings | 25 | 0 |
| 2025 | sessions | 123 | 0 |
| 2026 | meetings | 27 | 0 |
| 2026 | sessions | 131 | 0 |

## Valores categóricos

| Endpoint | Campo | Valores (filas) |
| --- | --- | --- |
| stints | compound | INTERMEDIATE (233), HARD (162), MEDIUM (143), SOFT (136), WET (7) |
| race_control | category | Flag (550), Other (370), SafetyCar (42), SessionStatus (30), Drs (24), CarEvent (7) |
| race_control | flag | None (473), BLUE (238), CLEAR (142), YELLOW (69), DOUBLE YELLOW (62), GREEN (19), CHEQUERED (10), RED (6), BLACK AND WHITE (4) |
| race_control | scope | None (473), Sector (250), Driver (242), Track (58) |
| weather | rainfall | 0 (1408), 1 (251) |

## Controles por sesión

| session_key | Sesión | Pilotos con huecos | Vueltas faltantes | Solapamientos (DQ-05) | Vueltas huérfanas (DQ-06) | Repetidos en race_control por (sesión, fecha) |
| --- | --- | --- | --- | --- | --- | --- |
| 9472 | 2024 Sakhir Race | 0 | 0 | 0 | 0 | 1 |
| 9672 | 2024 Shanghai Sprint | 0 | 0 | 0 | 0 | 0 |
| 9673 | 2024 Shanghai Race | 0 | 0 | 0 | 0 | 0 |
| 7787 | 2023 Melbourne Race | 0 | 0 | 0 | 0 | 8 |
| 9149 | 2023 Zandvoort Race | 0 | 0 | 0 | 0 | 1 |
| 9636 | 2024 Interlagos Race | 0 | 0 | 0 | 0 | 1 |
| 9693 | 2025 Melbourne Race | 0 | 0 | 0 | 0 | 1 |
| 9947 | 2025 Silverstone Race | 0 | 0 | 0 | 0 | 9 |
| 11234 | 2026 Melbourne Race | 0 | 0 | 0 | 0 | 2 |
| 11428 | 2026 Lusail Race | 8 | 8 | 0 | 0 | 3 |

## Solapamientos de stints

No se encontraron.

## `lap_duration` por sesión (segundos)

| Sesión | Con valor | Nulos | Mín. | p50 | p95 | Máx. | Fuera de 60–200 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2024 Sakhir Race | 1129 | 0 | 92.608 | 97.056 | 103.071 | 170.266 | 0 |
| 2024 Shanghai Sprint | 378 | 1 | 100.331 | 102.648 | 105.026 | 127.395 | 0 |
| 2024 Shanghai Race | 1029 | 4 | 97.81 | 102.107 | 146.353 | 221.52 | 1 |
| 2023 Melbourne Race | 993 | 13 | 80.235 | 83.222 | 226.882 | 2014.652 | 65 |
| 2023 Zandvoort Race | 1340 | 4 | 73.837 | 77.859 | 125.904 | 2625.541 | 17 |
| 2024 Interlagos Race | 1132 | 5 | 80.472 | 84.913 | 127.013 | 1557.824 | 17 |
| 2025 Melbourne Race | 921 | 7 | 82.167 | 93.936 | 156.053 | 191.082 | 0 |
| 2025 Silverstone Race | 822 | 5 | 89.337 | 104.871 | 164.082 | 177.051 | 0 |
| 2026 Melbourne Race | 1003 | 5 | 82.091 | 85.228 | 112.196 | 1168.144 | 2 |
| 2026 Lusail Race | 1131 | 4 | 85.407 | 89.211 | 100.841 | 177.316 | 0 |

## Campos

### meetings

| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `circuit_image` | str | 0.0 | — | — |
| `circuit_info_url` | str | 0.0 | — | — |
| `circuit_key` | int | 0.0 | — | — |
| `circuit_short_name` | str | 0.0 | string | sí |
| `circuit_type` | str | 0.0 | — | — |
| `country_code` | str | 0.0 | — | — |
| `country_flag` | str | 0.0 | — | — |
| `country_key` | int | 0.0 | — | — |
| `country_name` | str | 0.0 | — | — |
| `date_end` | str | 0.0 | — | — |
| `date_start` | str | 0.0 | — | — |
| `gmt_offset` | str | 0.0 | — | — |
| `is_cancelled` | bool | 0.0 | — | — |
| `location` | str | 0.0 | — | — |
| `meeting_key` | int | 0.0 | int | sí |
| `meeting_name` | str | 0.0 | — | — |
| `meeting_official_name` | str | 0.0 | — | — |
| `year` | int | 0.0 | int | sí |

### sessions

| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `circuit_key` | int | 0.0 | — | — |
| `circuit_short_name` | str | 0.0 | — | — |
| `country_code` | str | 0.0 | — | — |
| `country_key` | int | 0.0 | — | — |
| `country_name` | str | 0.0 | — | — |
| `date_end` | str | 0.0 | — | — |
| `date_start` | str | 0.0 | — | — |
| `gmt_offset` | str | 0.0 | — | — |
| `is_cancelled` | bool | 0.0 | — | — |
| `location` | str | 0.0 | — | — |
| `meeting_key` | int | 0.0 | int | sí |
| `session_key` | int | 0.0 | int | sí |
| `session_name` | str | 0.0 | — | — |
| `session_type` | str | 0.0 | string | sí |
| `year` | int | 0.0 | — | — |

### drivers

| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `broadcast_name` | str | 0.0 | — | — |
| `country_code` | str | 41.18 | — | — |
| `driver_number` | int | 0.0 | int | sí |
| `first_name` | str | 0.0 | — | — |
| `full_name` | str | 0.0 | — | — |
| `headshot_url` | str | 2.94 | — | — |
| `last_name` | str | 0.0 | — | — |
| `meeting_key` | int | 0.0 | — | — |
| `name_acronym` | str | 0.0 | — | — |
| `session_key` | int | 0.0 | int | sí |
| `team_colour` | str | 0.0 | — | — |
| `team_name` | str | 0.0 | string | sí |

### laps

| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `date_start` | str | 0.07 | — | — |
| `driver_number` | int | 0.0 | int | sí |
| `duration_sector_1` | float | 1.06 | — | — |
| `duration_sector_2` | float | 0.42 | — | — |
| `duration_sector_3` | float | 1.1 | — | — |
| `i1_speed` | int | 16.29 | — | — |
| `i2_speed` | int | 0.41 | — | — |
| `is_pit_out_lap` | bool | 0.0 | boolean | sí |
| `lap_duration` | float | 0.48 | double | sí |
| `lap_number` | int | 0.0 | int | sí |
| `meeting_key` | int | 0.0 | — | — |
| `segments_sector_1` | list | 0.09 | — | — |
| `segments_sector_2` | list | 0.16 | — | — |
| `segments_sector_3` | list | 0.21 | — | — |
| `session_key` | int | 0.0 | int | sí |
| `st_speed` | int | 8.49 | — | — |

### stints

| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `compound` | str | 0.0 | string | sí |
| `driver_number` | int | 0.0 | int | sí |
| `lap_end` | int | 0.0 | int | sí |
| `lap_start` | int | 0.0 | int | sí |
| `meeting_key` | int | 0.0 | — | — |
| `session_key` | int | 0.0 | int | sí |
| `stint_number` | int | 0.0 | int | sí |
| `tyre_age_at_start` | int | 0.0 | — | — |

### pit

| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `date` | str | 0.0 | — | — |
| `driver_number` | int | 0.0 | int | sí |
| `lane_duration` | float | 0.0 | — | — |
| `lap_number` | int | 0.0 | int | sí |
| `meeting_key` | int | 0.0 | — | — |
| `pit_duration` | float | 0.0 | double | sí |
| `session_key` | int | 0.0 | int | sí |
| `stop_duration` | float | 65.84 | — | — |

### race_control

| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `category` | str | 0.0 | — | — |
| `date` | str | 0.0 | — | — |
| `driver_number` | int | 75.66 | — | — |
| `flag` | str | 46.24 | — | — |
| `lap_number` | int | 0.0 | — | — |
| `meeting_key` | int | 0.0 | — | — |
| `message` | str | 0.0 | — | — |
| `qualifying_phase` | sólo nulos | 100.0 | — | — |
| `scope` | str | 46.24 | — | — |
| `sector` | int | 75.56 | — | — |
| `session_key` | int | 0.0 | — | — |

### weather

| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `air_temperature` | float | 0.0 | — | — |
| `date` | str | 0.0 | — | — |
| `humidity` | float | 0.0 | — | — |
| `meeting_key` | int | 0.0 | — | — |
| `pressure` | float | 0.0 | — | — |
| `rainfall` | int | 0.0 | — | — |
| `session_key` | int | 0.0 | — | — |
| `track_temperature` | float | 0.0 | — | — |
| `wind_direction` | int | 0.0 | — | — |
| `wind_speed` | float | 0.0 | — | — |
