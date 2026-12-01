# T6. Volumetría

Generado por `python -m exploration.run_s1`. Datos: [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0.

Promedio por carrera sobre 9 carreras de la muestra (sin sprint). Es una muestra intencional: la extrapolación es una estimación.

| Endpoint | Filas | Bytes crudos | Bytes crudos gzip | Bytes JSONL gzip | Máx. crudos |
| --- | --- | --- | --- | --- | --- |
| drivers | 20 | 8278 | 1520 | 1529 | 9166 |
| laps | 1061 | 506315 | 36397 | 37104 | 635942 |
| stints | 73 | 10749 | 592 | 600 | 17874 |
| pit | 45 | 8070 | 881 | 889 | 18118 |
| race_control | 111 | 28284 | 2236 | 2245 | 43560 |
| weather | 175 | 37667 | 2614 | 2635 | 47645 |

## Extrapolación (6 endpoints por sesión, en MB = 10⁶ bytes)

| Temporadas | Carreras | Crudo | Crudo gzip | JSONL gzip |
| --- | --- | --- | --- | --- |
| 2023–2025 | 70 | 41.96 | 3.1 | 3.15 |
| 2023–2026 | 92 | 55.14 | 4.07 | 4.14 |

`meetings` y `sessions` de las cuatro temporadas suman 258202 bytes crudos y 21693 en JSONL gzip.

## Backfill con una solicitud cada 2.5 s

| Temporadas | Solicitudes por carrera | Total | Minutos mínimos |
| --- | --- | --- | --- |
| 2023–2025 | 6 endpoints | 426 | 17.8 |
| 2023–2025 | 8, repitiendo meetings y sessions | 560 | 23.3 |
| 2023–2026 | 6 endpoints | 560 | 23.3 |
| 2023–2026 | 8, repitiendo meetings y sessions | 736 | 30.7 |

Duración mínima calculada, no ejecutada. No incluye reintentos ni la subida al volumen.
