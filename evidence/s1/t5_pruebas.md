# T5. Pruebas específicas

Generado por `python -m exploration.run_s1`. Datos: [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0.

## a) Filtro de `meetings`

| Consulta | HTTP | Resultado |
| --- | --- | --- |
| `meetings?session_key=9472` | 404 | {"detail": "No results found."} |
| `meetings?meeting_key=1229` | 200 | 1 filas |

## b) Campos de `pit`

| session_key | Año | Filas | pit = lane | Nulos pit | Nulos lane | Nulos stop | stop > lane | lane mín. | lane máx. | lane > 60 s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 9472 | 2024 | 43 | 43/43 | 0 | 0 | 43 | 0 | 23.8 | 74.7 | 1 |
| 9672 | 2024 | 1 | 1/1 | 0 | 0 | 1 | 0 | 23.3 | 23.3 | 0 |
| 9673 | 2024 | 40 | 40/40 | 0 | 0 | 40 | 0 | 22.0 | 93.2 | 1 |
| 7787 | 2023 | 0 | 0/0 | 0 | 0 | 0 | 0 | — | — | 0 |
| 9149 | 2023 | 101 | 101/101 | 0 | 0 | 101 | 0 | 18.7 | 2483.3 | 17 |
| 9636 | 2024 | 35 | 35/35 | 0 | 0 | 23 | 0 | 24.573 | 1425.7 | 17 |
| 9693 | 2025 | 82 | 82/82 | 0 | 0 | 48 | 0 | 12.8 | 26.214 | 0 |
| 9947 | 2025 | 35 | 35/35 | 0 | 0 | 7 | 0 | 28.182 | 40.28 | 0 |
| 11234 | 2026 | 26 | 26/26 | 0 | 0 | 1 | 0 | 17.664 | 36.686 | 0 |
| 11428 | 2026 | 41 | 41/41 | 0 | 0 | 2 | 0 | 27.823 | 79.012 | 1 |

Relación con `is_pit_out_lap` (L = `pit.lap_number`):

| session_key | Paradas | Salida en L+1 | Salida en L | Sin vuelta L+1 | L+1 sin marca | Sin lap_number | Salidas sin pit en L-1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 9472 | 43 | 43 | 0 | 0 | 0 | 0 | 0 |
| 9672 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| 9673 | 40 | 40 | 0 | 0 | 0 | 0 | 0 |
| 7787 | 0 | 0 | 0 | 0 | 0 | 0 | 65 |
| 9149 | 101 | 101 | 0 | 0 | 0 | 0 | 0 |
| 9636 | 35 | 35 | 0 | 0 | 0 | 0 | 0 |
| 9693 | 82 | 82 | 0 | 0 | 0 | 0 | 0 |
| 9947 | 35 | 35 | 0 | 0 | 0 | 0 | 0 |
| 11234 | 26 | 17 | 1 | 1 | 7 | 0 | 15 |
| 11428 | 41 | 41 | 0 | 0 | 0 | 0 | 0 |

## c) Auto de seguridad y virtual en `race_control`

| flag | message (category = SafetyCar) | Veces |
| --- | --- | --- |
| — | SAFETY CAR DEPLOYED | 13 |
| — | SAFETY CAR IN THIS LAP | 10 |
| — | SAFETY CAR THROUGH THE PIT LANE | 1 |
| — | VIRTUAL SAFETY CAR DEPLOYED | 6 |
| — | VIRTUAL SAFETY CAR ENDING | 4 |
| — | VSC DEPLOYED | 4 |
| — | VSC ENDING | 4 |

Mensajes de otras categorías que mencionan auto de seguridad o VSC:

| category | message | Veces |
| --- | --- | --- |
| Other | FIA STEWARDS: 10 SECOND TIME PENALTY FOR CAR 2 (SAR) - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: 10 SECOND TIME PENALTY FOR CAR 81 (PIA) - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: INCIDENT INVOLVING CAR 14 (ALO) NO FURTHER ACTION - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: INCIDENT INVOLVING CAR 14 (ALO) UNDER INVESTIGATION - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: INCIDENT INVOLVING CAR 22 (TSU) NO FURTHER ACTION - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: INCIDENT INVOLVING CAR 22 (TSU) UNDER INVESTIGATION - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: INCIDENT INVOLVING CAR 23 (ALB) NO FURTHER ACTION - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: INCIDENT INVOLVING CAR 23 (ALB) UNDER INVESTIGATION - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: INCIDENT INVOLVING CAR 44 (HAM) NO FURTHER ACTION - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: INCIDENT INVOLVING CAR 44 (HAM) UNDER INVESTIGATION - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: INCIDENT INVOLVING CAR 81 (PIA) UNDER INVESTIGATION - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: INCIDENT INVOLVING CARS 2 (SAR) AND 27 (HUL) UNDER INVESTIGATION - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: INCIDENT INVOLVING CARS 27 (HUL) AND 3 (RIC) WILL BE INVESTIGATED AFTER THE RACE - SAFETY CAR INFRINGEMENT | 1 |
| Other | FIA STEWARDS: PENALTY SERVED - 10 SECOND TIME PENALTY FOR CAR 81 (PIA) - SAFETY CAR INFRINGEMENT | 1 |
| Other | FORMATION LAP WILL BE STARTED BEHIND THE SAFETY CAR | 1 |
| Other | INCIDENT INVOLVING CAR 14 (ALO) NOTED - SAFETY CAR INFRINGEMENT | 1 |
| Other | INCIDENT INVOLVING CAR 22 (TSU) NOTED - SAFETY CAR INFRINGEMENT | 1 |
| Other | INCIDENT INVOLVING CAR 23 (ALB) NOTED - SAFETY CAR INFRINGEMENT | 1 |
| Other | INCIDENT INVOLVING CAR 44 (HAM) NOTED - SAFETY CAR INFRINGEMENT | 1 |
| Other | INCIDENT INVOLVING CAR 81 (PIA) NOTED - SAFETY CAR INFRINGEMENT | 1 |
| Other | INCIDENT INVOLVING CARS 2 (SAR) AND 27 (HUL) NOTED - SAFETY CAR INFRINGEMENT | 1 |
| Other | INCIDENT INVOLVING CARS 27 (HUL) AND 3 (RIC) NOTED - SAFETY CAR INFRINGEMENT | 1 |
| Other | LAPPED CAR MAY NOW OVERTAKE THE SAFETY CAR: 87 | 1 |
| Other | LAPPED CARS MAY NOW OVERTAKE THE SAFETY CAR: 5, 31, 87, 30 | 1 |
| Other | SAFETY CAR WILL ENTER PITS: ROLLING START PROCEDURE | 2 |
| Other | SAFETY CAR WILL USE START/FINISH STRAIGHT | 1 |
| Other | THE SAFETY CAR WILL STAY OUT FOR 2 LAPS  | 1 |

| session_key | Mensajes | lap_number nulo | SafetyCar | SafetyCar sin lap_number | flag = RED |
| --- | --- | --- | --- | --- | --- |
| 9472 | 71 | 0 | 0 | 0 | 0 |
| 9672 | 21 | 0 | 0 | 0 | 0 |
| 9673 | 58 | 0 | 5 | 0 | 0 |
| 7787 | 111 | 0 | 6 | 0 | 4 |
| 9149 | 78 | 0 | 3 | 0 | 1 |
| 9636 | 111 | 0 | 5 | 0 | 1 |
| 9693 | 115 | 0 | 7 | 0 | 0 |
| 9947 | 158 | 0 | 8 | 0 | 0 |
| 11234 | 169 | 0 | 6 | 0 | 0 |
| 11428 | 131 | 0 | 2 | 0 | 0 |

### Secuencia en las sesiones con bandera roja y en Shanghai

| session_key | Fecha | Vuelta | category | message |
| --- | --- | --- | --- | --- |
| 9673 | 2024-04-21T07:03:36.841000+00:00 | 1 | SessionStatus | SESSION STARTED |
| 9673 | 2024-04-21T07:39:16+00:00 | 22 | SafetyCar | VIRTUAL SAFETY CAR DEPLOYED |
| 9673 | 2024-04-21T07:43:21+00:00 | 23 | SafetyCar | SAFETY CAR DEPLOYED |
| 9673 | 2024-04-21T07:49:36+00:00 | 26 | SafetyCar | SAFETY CAR IN THIS LAP |
| 9673 | 2024-04-21T07:53:02+00:00 | 27 | SafetyCar | SAFETY CAR DEPLOYED |
| 9673 | 2024-04-21T08:00:59+00:00 | 31 | SafetyCar | SAFETY CAR IN THIS LAP |
| 9673 | 2024-04-21T08:44:29+00:00 | 56 | Flag | CHEQUERED FLAG |
| 9673 | 2024-04-21T08:44:37.962000+00:00 | 56 | SessionStatus | SESSION FINISHED |
| 7787 | 2023-04-02T05:03:18.684000+00:00 | 1 | SessionStatus | SESSION STARTED |
| 7787 | 2023-04-02T05:04:27+00:00 | 1 | SafetyCar | SAFETY CAR DEPLOYED |
| 7787 | 2023-04-02T05:07:27+00:00 | 3 | SafetyCar | SAFETY CAR IN THIS LAP |
| 7787 | 2023-04-02T05:14:24+00:00 | 7 | SafetyCar | SAFETY CAR DEPLOYED |
| 7787 | 2023-04-02T05:17:02+00:00 | 8 | Flag | RED FLAG |
| 7787 | 2023-04-02T05:17:02.518000+00:00 | 8 | SessionStatus | SESSION ABORTED |
| 7787 | 2023-04-02T05:33:00.429000+00:00 | 9 | SessionStatus | SESSION STARTED |
| 7787 | 2023-04-02T05:48:36+00:00 | 18 | SafetyCar | VIRTUAL SAFETY CAR DEPLOYED |
| 7787 | 2023-04-02T05:50:38+00:00 | 19 | SafetyCar | VIRTUAL SAFETY CAR ENDING |
| 7787 | 2023-04-02T06:38:32+00:00 | 54 | SafetyCar | SAFETY CAR DEPLOYED |
| 7787 | 2023-04-02T06:41:07+00:00 | 55 | Flag | RED FLAG |
| 7787 | 2023-04-02T06:41:07.569000+00:00 | 55 | SessionStatus | SESSION ABORTED |
| 7787 | 2023-04-02T06:56:00.419000+00:00 | 56 | SessionStatus | SESSION STARTED |
| 7787 | 2023-04-02T07:00:26+00:00 | 57 | Flag | RED FLAG |
| 7787 | 2023-04-02T07:00:26.572000+00:00 | 57 | SessionStatus | SESSION ABORTED |
| 7787 | 2023-04-02T07:32:01+00:00 | 58 | Other | RACE WILL RESUME AT 17:33 - ROLLING START PROCEDURE |
| 7787 | 2023-04-02T07:33:00.456000+00:00 | 58 | SessionStatus | SESSION STARTED |
| 7787 | 2023-04-02T07:34:06+00:00 | 58 | Other | SAFETY CAR WILL ENTER PITS: ROLLING START PROCEDURE |
| 7787 | 2023-04-02T07:35:57.313000+00:00 | 58 | SessionStatus | SESSION FINISHED |
| 7787 | 2023-04-02T07:35:58+00:00 | 58 | Flag | CHEQUERED FLAG |
| 7787 | 2023-04-02T07:37:06+00:00 | 58 | Flag | RED FLAG |
| 9149 | 2023-08-27T13:03:05.333000+00:00 | 1 | SessionStatus | SESSION STARTED |
| 9149 | 2023-08-27T13:26:04+00:00 | 16 | SafetyCar | SAFETY CAR DEPLOYED |
| 9149 | 2023-08-27T13:34:57+00:00 | 21 | SafetyCar | SAFETY CAR IN THIS LAP |
| 9149 | 2023-08-27T14:30:29+00:00 | 64 | SafetyCar | VIRTUAL SAFETY CAR DEPLOYED |
| 9149 | 2023-08-27T14:31:15.895000+00:00 | 64 | SessionStatus | SESSION ABORTED |
| 9149 | 2023-08-27T14:31:16+00:00 | 64 | Flag | RED FLAG |
| 9149 | 2023-08-27T15:07:08+00:00 | 65 | Other | RACE WILL RESUME AT 17:14 - ROLLING START PROCEDURE |
| 9149 | 2023-08-27T15:14:00.131000+00:00 | 65 | SessionStatus | SESSION STARTED |
| 9149 | 2023-08-27T15:17:24+00:00 | 66 | Other | SAFETY CAR WILL ENTER PITS: ROLLING START PROCEDURE |
| 9149 | 2023-08-27T15:27:08+00:00 | 72 | Flag | CHEQUERED FLAG |
| 9149 | 2023-08-27T15:27:09.992000+00:00 | 72 | SessionStatus | SESSION FINISHED |
| 9636 | 2024-11-03T15:49:57.515000+00:00 | 1 | SessionStatus | SESSION STARTED |
| 9636 | 2024-11-03T16:28:21+00:00 | 28 | SafetyCar | VIRTUAL SAFETY CAR DEPLOYED |
| 9636 | 2024-11-03T16:29:50+00:00 | 28 | SafetyCar | VIRTUAL SAFETY CAR ENDING |
| 9636 | 2024-11-03T16:32:53+00:00 | 30 | SafetyCar | SAFETY CAR DEPLOYED |
| 9636 | 2024-11-03T16:37:21.752000+00:00 | 32 | SessionStatus | SESSION ABORTED |
| 9636 | 2024-11-03T16:37:22+00:00 | 32 | Flag | RED FLAG |
| 9636 | 2024-11-03T17:00:01+00:00 | 33 | Other | RACE WILL RESUME AT 14:06 - ROLLING START PROCEDURE |
| 9636 | 2024-11-03T17:00:20+00:00 | 33 | Other | RACE WILL RESUME AT 14:02 - ROLLING START PROCEDURE |
| 9636 | 2024-11-03T17:02:00.390000+00:00 | 33 | SessionStatus | SESSION STARTED |
| 9636 | 2024-11-03T17:02:36+00:00 | 33 | Other | ROLLING START |
| 9636 | 2024-11-03T17:13:14+00:00 | 39 | SafetyCar | SAFETY CAR DEPLOYED |
| 9636 | 2024-11-03T17:18:04+00:00 | 42 | SafetyCar | SAFETY CAR IN THIS LAP |
| 9636 | 2024-11-03T17:56:52+00:00 | 69 | Flag | CHEQUERED FLAG |
| 9636 | 2024-11-03T17:56:52.172000+00:00 | 69 | SessionStatus | SESSION FINISHED |

## d) Paginación o truncamiento

Referencia: `session_result.number_of_laps` (consulta adicional a los seis endpoints) y `stints.lap_end`.

| session_key | Filas en laps | Suma oficial | Pilotos con dato oficial | Sin dato oficial | Pilotos con diferencia | stint_end ≠ vuelta máx. |
| --- | --- | --- | --- | --- | --- | --- |
| 9472 | 1129 | 1129 | 20 | 0 | 0 | 0 |
| 9672 | 379 | 378 | 20 | 0 | 1 | 1 |
| 9673 | 1033 | 1030 | 20 | 0 | 3 | 3 |
| 7787 | 1006 | 995 | 20 | 0 | 11 | 10 |
| 9149 | 1344 | 1341 | 20 | 0 | 3 | 3 |
| 9636 | 1137 | 1103 | 19 | 1 | 3 | 2 |
| 9693 | 928 | 921 | 20 | 0 | 7 | 4 |
| 9947 | 827 | 822 | 20 | 0 | 5 | 3 |
| 11234 | 1008 | 1003 | 22 | 0 | 5 | 3 |
| 11428 | 1135 | 1139 | 22 | 0 | 12 | 4 |

| session_key | Piloto | Filas | Vuelta máx. | stint_end | Oficial | Vueltas faltantes | lap_duration de la última fila |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 9672 | 14 | 18 | 18 | 17 | 17 | — | — |
| 9673 | 3 | 34 | 34 | 33 | 33 | — | — |
| 9673 | 22 | 27 | 27 | 26 | 26 | — | — |
| 9673 | 77 | 20 | 20 | 19 | 19 | — | — |
| 7787 | 1 | 59 | 59 | 58 | 58 | — | — |
| 7787 | 2 | 57 | 57 | 56 | 56 | — | — |
| 7787 | 10 | 57 | 57 | 56 | 56 | — | — |
| 7787 | 14 | 59 | 59 | 58 | 58 | — | — |
| 7787 | 16 | 1 | 1 | 1 | 0 | — | — |
| 7787 | 20 | 53 | 53 | 52 | 52 | — | — |
| 7787 | 21 | 57 | 57 | 56 | 56 | — | — |
| 7787 | 23 | 7 | 7 | 6 | 6 | — | — |
| 7787 | 31 | 57 | 57 | 56 | 56 | — | — |
| 7787 | 44 | 59 | 59 | 58 | 58 | — | — |
| 7787 | 63 | 18 | 18 | 17 | 17 | — | — |
| 9149 | 2 | 15 | 15 | 14 | 14 | — | — |
| 9149 | 16 | 42 | 42 | 41 | 41 | — | — |
| 9149 | 24 | 63 | 63 | 62 | 62 | — | — |
| 9636 | 18 | 1 | 1 | 1 | 0 | — | — |
| 9636 | 43 | 31 | 31 | 31 | 30 | — | — |
| 9636 | 55 | 39 | 39 | 38 | 38 | — | — |
| 9693 | 4 | 58 | 58 | 57 | 57 | — | — |
| 9693 | 5 | 46 | 46 | 45 | 45 | — | — |
| 9693 | 6 | 1 | 1 | 1 | 0 | — | — |
| 9693 | 7 | 1 | 1 | 1 | 0 | — | — |
| 9693 | 14 | 33 | 33 | 32 | 32 | — | — |
| 9693 | 30 | 47 | 47 | 46 | 46 | — | — |
| 9693 | 55 | 1 | 1 | 1 | 0 | — | — |
| 9947 | 5 | 4 | 4 | 3 | 3 | — | — |
| 9947 | 6 | 18 | 18 | 17 | 17 | — | — |
| 9947 | 12 | 24 | 24 | 23 | 23 | — | — |
| 9947 | 30 | 1 | 1 | 1 | 0 | — | — |
| 9947 | 43 | 1 | 1 | 1 | 0 | — | — |
| 11234 | 6 | 11 | 11 | 10 | 10 | — | — |
| 11234 | 14 | 22 | 22 | 21 | 21 | — | — |
| 11234 | 27 | 1 | 1 | 1 | 0 | — | — |
| 11234 | 77 | 16 | 16 | 15 | 15 | — | — |
| 11234 | 81 | 1 | 1 | — | 0 | — | — |
| 11428 | 5 | 55 | 56 | 56 | 56 | 22 | 88.483 |
| 11428 | 6 | 56 | 57 | 57 | 57 | 22 | 86.602 |
| 11428 | 12 | 58 | 58 | 57 | 57 | — | — |
| 11428 | 14 | 35 | 35 | 34 | 34 | — | — |
| 11428 | 16 | 56 | 57 | 57 | 57 | 22 | 87.201 |
| 11428 | 18 | 26 | 26 | 25 | 25 | — | — |
| 11428 | 27 | 55 | 56 | 56 | 56 | 22 | 89.891 |
| 11428 | 30 | 55 | 56 | 56 | 56 | 22 | 87.296 |
| 11428 | 41 | 13 | 13 | 12 | 12 | — | — |
| 11428 | 43 | 55 | 56 | 56 | 56 | 22 | 88.045 |
| 11428 | 44 | 56 | 57 | 57 | 57 | 22 | 87.285 |
| 11428 | 87 | 55 | 56 | 56 | 56 | 22 | 87.991 |

## e) Reproducibilidad (`session_key=9472`)

| Endpoint | 1ª descarga | 2ª descarga | sha256 crudo 1 | sha256 crudo 2 | Crudo igual | Contenido canónico igual |
| --- | --- | --- | --- | --- | --- | --- |
| drivers | 2026-12-01T12:58:05+00:00 | 2026-12-01T13:01:05+00:00 | 41e18f46976d1827 | 41e18f46976d1827 | sí | sí |
| laps | 2026-12-01T12:58:08+00:00 | 2026-12-01T13:01:08+00:00 | 2cc77172d82e2262 | 2cc77172d82e2262 | sí | sí |
| stints | 2026-12-01T12:58:10+00:00 | 2026-12-01T13:01:10+00:00 | aa7152d61e6c68b7 | aa7152d61e6c68b7 | sí | sí |
| pit | 2026-12-01T12:58:12+00:00 | 2026-12-01T13:01:13+00:00 | b3c94c4df7ccc985 | b3c94c4df7ccc985 | sí | sí |
| race_control | 2026-12-01T12:58:15+00:00 | 2026-12-01T13:01:15+00:00 | 4208c7da50c96480 | 4208c7da50c96480 | sí | sí |
| weather | 2026-12-01T12:58:17+00:00 | 2026-12-01T13:01:18+00:00 | f34ec17b5577bc36 | f34ec17b5577bc36 | sí | sí |

Mide estabilidad entre dos descargas cercanas en el tiempo; la estabilidad a 24 h se mide con el snapshot (T7).
