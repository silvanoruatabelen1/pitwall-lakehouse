# Paso 0 de S3: volumen de landing y tipos de la carga de 2024

Generado con `exploration/s3_step0.py` (sólo lectura).

## Inventario y reconciliación

- Líneas del manifiesto: 146; por estado: {'SUCCEEDED': 146}.
- Archivos de datos: 146 (144 por sesión y 2 catálogos).
- Otros archivos bajo `landing` además del manifiesto: ninguno.
- Temporadas en las rutas: ['2024'].
- Diferencias en líneas, bytes, archivos huérfanos o claves repetidas: 0.
- Filas con `session_key` (o `year` en catálogos) distinto del de la ruta: ninguna.

| Endpoint | Archivos | Filas |
|---|---|---|
| drivers | 24 | 479 |
| laps | 24 | 26629 |
| meetings | 1 | 25 |
| pit | 24 | 825 |
| race_control | 24 | 2174 |
| sessions | 1 | 24 |
| stints | 24 | 1309 |
| weather | 24 | 3690 |
| **Total** | 146 | 35155 |

## Tipos JSON por campo (todas las filas de todos los archivos)

`null %` cuenta los nulos explícitos; `ausente` son filas sin la clave. `int/float` marca tipos mezclados y `sólo nulos` los campos sin ningún valor.

### drivers

| Campo | Tipos (sin contar nulos) | null % | ausente | Marca |
|---|---|---|---|---|
| `broadcast_name` | str (479) | 0.00 | 0 |  |
| `country_code` | str (479) | 0.00 | 0 |  |
| `driver_number` | int (479) | 0.00 | 0 |  |
| `first_name` | str (479) | 0.00 | 0 |  |
| `full_name` | str (479) | 0.00 | 0 |  |
| `headshot_url` | str (460) | 3.97 | 0 |  |
| `last_name` | str (479) | 0.00 | 0 |  |
| `meeting_key` | int (479) | 0.00 | 0 |  |
| `name_acronym` | str (479) | 0.00 | 0 |  |
| `session_key` | int (479) | 0.00 | 0 |  |
| `team_colour` | str (479) | 0.00 | 0 |  |
| `team_name` | str (479) | 0.00 | 0 |  |

### laps

| Campo | Tipos (sin contar nulos) | null % | ausente | Marca |
|---|---|---|---|---|
| `date_start` | str (26615) | 0.05 | 0 |  |
| `driver_number` | int (26629) | 0.00 | 0 |  |
| `duration_sector_1` | float (26455) | 0.65 | 0 |  |
| `duration_sector_2` | float (26582) | 0.18 | 0 |  |
| `duration_sector_3` | float (26553) | 0.29 | 0 |  |
| `i1_speed` | int (22473) | 15.61 | 0 |  |
| `i2_speed` | int (26559) | 0.26 | 0 |  |
| `is_pit_out_lap` | bool (26629) | 0.00 | 0 |  |
| `lap_duration` | float (26543) | 0.32 | 0 |  |
| `lap_number` | int (26629) | 0.00 | 0 |  |
| `meeting_key` | int (26629) | 0.00 | 0 |  |
| `segments_sector_1` | list (26607); elementos: {'null': 20699, 'int': 174059} | 0.08 | 0 |  |
| `segments_sector_2` | list (26605); elementos: {'int': 216687, 'null': 38} | 0.09 | 0 |  |
| `segments_sector_3` | list (26599); elementos: {'int': 184494, 'null': 2} | 0.11 | 0 |  |
| `session_key` | int (26629) | 0.00 | 0 |  |
| `st_speed` | int (24434) | 8.24 | 0 |  |

### meetings

| Campo | Tipos (sin contar nulos) | null % | ausente | Marca |
|---|---|---|---|---|
| `circuit_image` | str (25) | 0.00 | 0 |  |
| `circuit_info_url` | str (25) | 0.00 | 0 |  |
| `circuit_key` | int (25) | 0.00 | 0 |  |
| `circuit_short_name` | str (25) | 0.00 | 0 |  |
| `circuit_type` | str (25) | 0.00 | 0 |  |
| `country_code` | str (25) | 0.00 | 0 |  |
| `country_flag` | str (25) | 0.00 | 0 |  |
| `country_key` | int (25) | 0.00 | 0 |  |
| `country_name` | str (25) | 0.00 | 0 |  |
| `date_end` | str (25) | 0.00 | 0 |  |
| `date_start` | str (25) | 0.00 | 0 |  |
| `gmt_offset` | str (25) | 0.00 | 0 |  |
| `is_cancelled` | bool (25) | 0.00 | 0 |  |
| `location` | str (25) | 0.00 | 0 |  |
| `meeting_key` | int (25) | 0.00 | 0 |  |
| `meeting_name` | str (25) | 0.00 | 0 |  |
| `meeting_official_name` | str (25) | 0.00 | 0 |  |
| `year` | int (25) | 0.00 | 0 |  |

### pit

| Campo | Tipos (sin contar nulos) | null % | ausente | Marca |
|---|---|---|---|---|
| `date` | str (825) | 0.00 | 0 |  |
| `driver_number` | int (825) | 0.00 | 0 |  |
| `lane_duration` | float (825) | 0.00 | 0 |  |
| `lap_number` | int (825) | 0.00 | 0 |  |
| `meeting_key` | int (825) | 0.00 | 0 |  |
| `pit_duration` | float (825) | 0.00 | 0 |  |
| `session_key` | int (825) | 0.00 | 0 |  |
| `stop_duration` | float (149) | 81.94 | 0 |  |

### race_control

| Campo | Tipos (sin contar nulos) | null % | ausente | Marca |
|---|---|---|---|---|
| `category` | str (2174) | 0.00 | 0 |  |
| `date` | str (2174) | 0.00 | 0 |  |
| `driver_number` | int (701) | 67.76 | 0 |  |
| `flag` | str (1148) | 47.19 | 0 |  |
| `lap_number` | int (2173) | 0.05 | 0 |  |
| `meeting_key` | int (2174) | 0.00 | 0 |  |
| `message` | str (2174) | 0.00 | 0 |  |
| `qualifying_phase` | — | 100.00 | 0 | sólo nulos |
| `scope` | str (1148) | 47.19 | 0 |  |
| `sector` | int (356) | 83.62 | 0 |  |
| `session_key` | int (2174) | 0.00 | 0 |  |

### sessions

| Campo | Tipos (sin contar nulos) | null % | ausente | Marca |
|---|---|---|---|---|
| `circuit_key` | int (24) | 0.00 | 0 |  |
| `circuit_short_name` | str (24) | 0.00 | 0 |  |
| `country_code` | str (24) | 0.00 | 0 |  |
| `country_key` | int (24) | 0.00 | 0 |  |
| `country_name` | str (24) | 0.00 | 0 |  |
| `date_end` | str (24) | 0.00 | 0 |  |
| `date_start` | str (24) | 0.00 | 0 |  |
| `gmt_offset` | str (24) | 0.00 | 0 |  |
| `is_cancelled` | bool (24) | 0.00 | 0 |  |
| `location` | str (24) | 0.00 | 0 |  |
| `meeting_key` | int (24) | 0.00 | 0 |  |
| `session_key` | int (24) | 0.00 | 0 |  |
| `session_name` | str (24) | 0.00 | 0 |  |
| `session_type` | str (24) | 0.00 | 0 |  |
| `year` | int (24) | 0.00 | 0 |  |

### stints

| Campo | Tipos (sin contar nulos) | null % | ausente | Marca |
|---|---|---|---|---|
| `compound` | str (1309) | 0.00 | 0 |  |
| `driver_number` | int (1309) | 0.00 | 0 |  |
| `lap_end` | int (1309) | 0.00 | 0 |  |
| `lap_start` | int (1309) | 0.00 | 0 |  |
| `meeting_key` | int (1309) | 0.00 | 0 |  |
| `session_key` | int (1309) | 0.00 | 0 |  |
| `stint_number` | int (1309) | 0.00 | 0 |  |
| `tyre_age_at_start` | int (1309) | 0.00 | 0 |  |

### weather

| Campo | Tipos (sin contar nulos) | null % | ausente | Marca |
|---|---|---|---|---|
| `air_temperature` | float (3690) | 0.00 | 0 |  |
| `date` | str (3690) | 0.00 | 0 |  |
| `humidity` | float (3690) | 0.00 | 0 |  |
| `meeting_key` | int (3690) | 0.00 | 0 |  |
| `pressure` | float (3690) | 0.00 | 0 |  |
| `rainfall` | int (3690) | 0.00 | 0 |  |
| `session_key` | int (3690) | 0.00 | 0 |  |
| `track_temperature` | float (3690) | 0.00 | 0 |  |
| `wind_direction` | int (3690) | 0.00 | 0 |  |
| `wind_speed` | float (3690) | 0.00 | 0 |  |

Datos de [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0.
