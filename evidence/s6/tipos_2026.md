# Paso 0 de la carga incremental de S3: archivos nuevos del volumen

Generado con `exploration/s3_incremental_step0.py` (sólo lectura).

## Manifiesto y volumen

- Líneas del manifiesto: 300 antes, 440 ahora (140 nuevas); sha256 actual `000a48e0aa8395e80fa97eef816165ee8a1d3904ef39cdcd13fb9e5fb955d346`.
- Las 300 líneas anteriores, idénticas byte a byte: sí.
- Corridas de las líneas nuevas: ['52291841642-1']; temporadas: [2026].
- Estados de las líneas nuevas: {'SUCCEEDED': 140}.
- Pares FAILED o EMPTY: ninguno.
- Archivos nuevos en el volumen: 140; los 300 de la copia conservan su tamaño: sí.
- Nombre de los archivos nuevos: `part-<run_id>.json.gz` con el run_id de su línea: sí.
- Sesiones por endpoint: 23 sesiones, cada una con [6] endpoints -> 138 particiones por sesión.
- Catálogos: ['meetings', 'sessions'].
- Diferencias (líneas, bytes, nombres, huérfanos, claves repetidas): 0.

| Endpoint | Archivos | Filas (record_count) |
|---|---|---|
| drivers | 23 | 506 |
| laps | 23 | 26907 |
| meetings | 1 | 27 |
| pit | 23 | 940 |
| race_control | 23 | 4172 |
| sessions | 1 | 25 |
| stints | 23 | 1445 |
| weather | 23 | 3826 |
| **Total** | 140 | 37848 |

## Tipos JSON de 2026 frente a 2024 y 2025 y a Bronze

- Campos nuevos en 2026 (no estaban en 2024):
  - ninguno
- Campos de 2024 que desaparecen en 2026:
  - ninguno
- Campos cuyo tipo JSON cambió de 2024 a 2026:
  - drivers.country_code: 2024 ['str'] -> 2026 []
  - laps.duration_sector_2: 2024 ['float'] -> 2026 ['float', 'int']
  - laps.lap_duration: 2024 ['float'] -> 2026 ['float', 'int']
- Campos nuevos en 2026 (no estaban en 2025):
  - ninguno
- Campos de 2025 que desaparecen en 2026:
  - ninguno
- Campos cuyo tipo JSON cambió de 2025 a 2026:
  - laps.duration_sector_2: 2025 ['float'] -> 2026 ['float', 'int']
  - laps.lap_duration: 2025 ['float'] -> 2026 ['float', 'int']
- Campos con tipos mezclados dentro de 2026:
  - laps.duration_sector_2: ['float', 'int']
  - laps.lap_duration: ['float', 'int']

### Efecto esperado en la carga

- Columnas de 2026 que no existen en la tabla de Bronze (evolución de esquema: el stream falla una vez con UNKNOWN_FIELD_EXCEPTION, actualiza el esquema y el reintento carga):
  - ninguno
- Valores de 2026 que no entran en el tipo actual de la columna (irían a `_rescued_data`):
  - ninguno
- Columnas de Bronze sin ningún valor en 2026 (quedan nulas):
  - ninguno

Datos de [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0.
