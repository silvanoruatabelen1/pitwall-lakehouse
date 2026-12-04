# T3. Extracción

Generado por `python -m exploration.run_s1`. Datos: [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0.

Respuestas: 84. Estados: {200: 83, 404: 1}. Tiempo por solicitud: mediana 0.289 s, máximo 1.002 s.

Cabeceras de límite de tasa (`Retry-After`, `X-RateLimit-*`): ninguna en estas respuestas.

## Registro acumulado de intentos

Incluye las consultas de prueba y los snapshots. Intentos: 93. Estados: {200: 91, 404: 2}. Reintentos: 0. Máximo en una ventana de 60 s: 25 (límite citado: 30; fuente a confirmar).

## Cabeceras observadas

Sólo se muestran valores de las cabeceras de contenido, caché y límite.

| Cabecera | Respuestas | Valores |
| --- | --- | --- |
| `connection` | 84 | — |
| `content-encoding` | 82 | gzip |
| `content-length` | 2 | — |
| `content-type` | 84 | application/json |
| `date` | 84 | — |
| `referrer-policy` | 84 | — |
| `server` | 84 | — |
| `transfer-encoding` | 82 | — |
| `vary` | 82 | — |
| `x-content-type-options` | 84 | — |
| `x-frame-options` | 84 | — |

## Solicitudes

| Endpoint | Filtro | HTTP | Filas | Bytes | Segundos | Fecha (UTC) |
| --- | --- | --- | --- | --- | --- | --- |
| meetings | `year=2023` | 200 | 24 | 18266 | 0.994 | 2026-12-01T12:57:46+00:00 |
| sessions | `year=2023` | 200 | 118 | 43181 | 0.289 | 2026-12-01T12:57:47+00:00 |
| meetings | `year=2024` | 200 | 25 | 18993 | 0.282 | 2026-12-01T12:57:50+00:00 |
| sessions | `year=2024` | 200 | 123 | 44993 | 0.288 | 2026-12-01T12:57:52+00:00 |
| meetings | `year=2025` | 200 | 25 | 19030 | 0.284 | 2026-12-01T12:57:55+00:00 |
| sessions | `year=2025` | 200 | 123 | 45052 | 0.289 | 2026-12-01T12:57:57+00:00 |
| meetings | `year=2026` | 200 | 27 | 20557 | 0.289 | 2026-12-01T12:58:00+00:00 |
| sessions | `year=2026` | 200 | 131 | 48130 | 0.29 | 2026-12-01T12:58:02+00:00 |
| drivers | `session_key=9472` | 200 | 20 | 8317 | 0.493 | 2026-12-01T12:58:05+00:00 |
| laps | `session_key=9472` | 200 | 1129 | 563928 | 0.734 | 2026-12-01T12:58:08+00:00 |
| stints | `session_key=9472` | 200 | 63 | 9036 | 0.284 | 2026-12-01T12:58:10+00:00 |
| pit | `session_key=9472` | 200 | 43 | 7686 | 0.287 | 2026-12-01T12:58:12+00:00 |
| race_control | `session_key=9472` | 200 | 71 | 18425 | 0.294 | 2026-12-01T12:58:15+00:00 |
| weather | `session_key=9472` | 200 | 157 | 33629 | 0.286 | 2026-12-01T12:58:17+00:00 |
| drivers | `session_key=9672` | 200 | 20 | 8317 | 0.289 | 2026-12-01T12:58:20+00:00 |
| laps | `session_key=9672` | 200 | 379 | 177967 | 0.379 | 2026-12-01T12:58:23+00:00 |
| stints | `session_key=9672` | 200 | 21 | 3041 | 0.278 | 2026-12-01T12:58:25+00:00 |
| pit | `session_key=9672` | 200 | 1 | 180 | 0.281 | 2026-12-01T12:58:27+00:00 |
| race_control | `session_key=9672` | 200 | 21 | 5646 | 0.289 | 2026-12-01T12:58:30+00:00 |
| weather | `session_key=9672` | 200 | 80 | 17196 | 0.285 | 2026-12-01T12:58:32+00:00 |
| drivers | `session_key=9673` | 200 | 20 | 8317 | 0.281 | 2026-12-01T12:58:35+00:00 |
| laps | `session_key=9673` | 200 | 1033 | 485256 | 0.67 | 2026-12-01T12:58:38+00:00 |
| stints | `session_key=9673` | 200 | 60 | 8654 | 0.281 | 2026-12-01T12:58:40+00:00 |
| pit | `session_key=9673` | 200 | 40 | 7147 | 0.292 | 2026-12-01T12:58:42+00:00 |
| race_control | `session_key=9673` | 200 | 58 | 15279 | 0.296 | 2026-12-01T12:58:45+00:00 |
| weather | `session_key=9673` | 200 | 165 | 35462 | 0.286 | 2026-12-01T12:58:47+00:00 |
| drivers | `session_key=7787` | 200 | 20 | 7724 | 0.285 | 2026-12-01T12:58:50+00:00 |
| laps | `session_key=7787` | 200 | 1006 | 470386 | 0.656 | 2026-12-01T12:58:53+00:00 |
| stints | `session_key=7787` | 200 | 85 | 12182 | 0.286 | 2026-12-01T12:58:55+00:00 |
| pit | `session_key=7787` | 404 | 0 | 30 | 0.277 | 2026-12-01T12:58:57+00:00 |
| race_control | `session_key=7787` | 200 | 111 | 27162 | 0.296 | 2026-12-01T12:59:00+00:00 |
| weather | `session_key=7787` | 200 | 222 | 47645 | 0.29 | 2026-12-01T12:59:02+00:00 |
| drivers | `session_key=9149` | 200 | 20 | 7599 | 0.287 | 2026-12-01T12:59:05+00:00 |
| laps | `session_key=9149` | 200 | 1344 | 635942 | 1.002 | 2026-12-01T12:59:08+00:00 |
| stints | `session_key=9149` | 200 | 121 | 17874 | 0.349 | 2026-12-01T12:59:10+00:00 |
| pit | `session_key=9149` | 200 | 101 | 18118 | 0.291 | 2026-12-01T12:59:12+00:00 |
| race_control | `session_key=9149` | 200 | 78 | 19752 | 0.281 | 2026-12-01T12:59:15+00:00 |
| weather | `session_key=9149` | 200 | 209 | 44935 | 0.299 | 2026-12-01T12:59:18+00:00 |
| drivers | `session_key=9636` | 200 | 20 | 7860 | 0.283 | 2026-12-01T12:59:20+00:00 |
| laps | `session_key=9636` | 200 | 1137 | 522095 | 0.934 | 2026-12-01T12:59:23+00:00 |
| stints | `session_key=9636` | 200 | 54 | 8140 | 0.282 | 2026-12-01T12:59:25+00:00 |
| pit | `session_key=9636` | 200 | 35 | 6361 | 0.283 | 2026-12-01T12:59:27+00:00 |
| race_control | `session_key=9636` | 200 | 111 | 28631 | 0.571 | 2026-12-01T12:59:30+00:00 |
| weather | `session_key=9636` | 200 | 201 | 42952 | 0.299 | 2026-12-01T12:59:33+00:00 |
| drivers | `session_key=9693` | 200 | 20 | 8315 | 0.297 | 2026-12-01T12:59:35+00:00 |
| laps | `session_key=9693` | 200 | 928 | 435236 | 0.655 | 2026-12-01T12:59:38+00:00 |
| stints | `session_key=9693` | 200 | 106 | 15843 | 0.286 | 2026-12-01T12:59:40+00:00 |
| pit | `session_key=9693` | 200 | 82 | 14705 | 0.289 | 2026-12-01T12:59:43+00:00 |
| race_control | `session_key=9693` | 200 | 115 | 28788 | 0.29 | 2026-12-01T12:59:45+00:00 |
| weather | `session_key=9693` | 200 | 178 | 38264 | 0.288 | 2026-12-01T12:59:48+00:00 |
| drivers | `session_key=9947` | 200 | 20 | 8184 | 0.28 | 2026-12-01T12:59:50+00:00 |
| laps | `session_key=9947` | 200 | 827 | 404275 | 0.634 | 2026-12-01T12:59:53+00:00 |
| stints | `session_key=9947` | 200 | 55 | 8167 | 0.284 | 2026-12-01T12:59:55+00:00 |
| pit | `session_key=9947` | 200 | 35 | 6336 | 0.285 | 2026-12-01T12:59:58+00:00 |
| race_control | `session_key=9947` | 200 | 158 | 38764 | 0.291 | 2026-12-01T13:00:00+00:00 |
| weather | `session_key=9947` | 200 | 155 | 33075 | 0.29 | 2026-12-01T13:00:03+00:00 |
| drivers | `session_key=11234` | 200 | 22 | 9166 | 0.287 | 2026-12-01T13:00:05+00:00 |
| laps | `session_key=11234` | 200 | 1008 | 483739 | 0.672 | 2026-12-01T13:00:08+00:00 |
| stints | `session_key=11234` | 200 | 53 | 7689 | 0.29 | 2026-12-01T13:00:10+00:00 |
| pit | `session_key=11234` | 200 | 26 | 4756 | 0.286 | 2026-12-01T13:00:13+00:00 |
| race_control | `session_key=11234` | 200 | 169 | 43560 | 0.29 | 2026-12-01T13:00:15+00:00 |
| weather | `session_key=11234` | 200 | 148 | 31949 | 0.295 | 2026-12-01T13:00:18+00:00 |
| drivers | `session_key=11428` | 200 | 22 | 9024 | 0.284 | 2026-12-01T13:00:20+00:00 |
| laps | `session_key=11428` | 200 | 1135 | 555979 | 0.952 | 2026-12-01T13:00:23+00:00 |
| stints | `session_key=11428` | 200 | 63 | 9158 | 0.292 | 2026-12-01T13:00:25+00:00 |
| pit | `session_key=11428` | 200 | 41 | 7489 | 0.286 | 2026-12-01T13:00:28+00:00 |
| race_control | `session_key=11428` | 200 | 131 | 34197 | 0.29 | 2026-12-01T13:00:30+00:00 |
| weather | `session_key=11428` | 200 | 144 | 31095 | 0.294 | 2026-12-01T13:00:33+00:00 |
| session_result | `session_key=9472` | 200 | 20 | 3665 | 0.283 | 2026-12-01T13:00:40+00:00 |
| session_result | `session_key=9672` | 200 | 20 | 3668 | 0.29 | 2026-12-01T13:00:43+00:00 |
| session_result | `session_key=9673` | 200 | 20 | 3667 | 0.281 | 2026-12-01T13:00:45+00:00 |
| session_result | `session_key=7787` | 200 | 20 | 3622 | 0.277 | 2026-12-01T13:00:48+00:00 |
| session_result | `session_key=9149` | 200 | 20 | 3668 | 0.294 | 2026-12-01T13:00:50+00:00 |
| session_result | `session_key=9636` | 200 | 20 | 3664 | 0.282 | 2026-12-01T13:00:53+00:00 |
| session_result | `session_key=9693` | 200 | 20 | 3651 | 0.286 | 2026-12-01T13:00:55+00:00 |
| session_result | `session_key=9947` | 200 | 20 | 3655 | 0.285 | 2026-12-01T13:00:58+00:00 |
| session_result | `session_key=11234` | 200 | 22 | 4036 | 0.282 | 2026-12-01T13:01:00+00:00 |
| session_result | `session_key=11428` | 200 | 22 | 4044 | 0.281 | 2026-12-01T13:01:03+00:00 |
| drivers | `session_key=9472` | 200 | 20 | 8317 | 0.287 | 2026-12-01T13:01:05+00:00 |
| laps | `session_key=9472` | 200 | 1129 | 563928 | 0.639 | 2026-12-01T13:01:08+00:00 |
| stints | `session_key=9472` | 200 | 63 | 9036 | 0.332 | 2026-12-01T13:01:10+00:00 |
| pit | `session_key=9472` | 200 | 43 | 7686 | 0.288 | 2026-12-01T13:01:13+00:00 |
| race_control | `session_key=9472` | 200 | 71 | 18425 | 0.291 | 2026-12-01T13:01:15+00:00 |
| weather | `session_key=9472` | 200 | 157 | 33629 | 0.292 | 2026-12-01T13:01:18+00:00 |
