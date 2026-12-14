Corrida 5: sin archivos nuevos, 1 intento. `python exploration/s3_verify.py --profile pitwall --label corrida5 --compare evidence/s3/verificacion_corrida4.json`.

| Tabla | Filas | Esperadas | Archivos | Rescatadas | Linaje nulo | Ruta ≠ | Versión | Filas nuevas |
|---|---|---|---|---|---|---|---|---|
| drivers | 958 | 958 | 48 | 0 | 0 | 0 | 3 | 0 |
| laps | 52894 | 52894 | 48 | 0 | 0 | 0 | 3 | 0 |
| meetings | 50 | 50 | 2 | 0 | 0 | 0 | 2 | 0 |
| pit | 1646 | 1646 | 48 | 0 | 0 | 0 | 3 | 0 |
| race_control | 4390 | 4390 | 48 | 0 | 0 | 0 | 3 | 0 |
| sessions | 48 | 48 | 2 | 0 | 0 | 0 | 2 | 0 |
| stints | 2627 | 2627 | 48 | 0 | 0 | 0 | 3 | 0 |
| weather | 7450 | 7450 | 48 | 0 | 0 | 0 | 3 | 0 |

_source_file distintos: 292 (manifiesto: 292); filas esperadas: 70063; corrida: {'run_id': 1096388442193256, 'result': 'SUCCESS', 'attempts': 1, 'task_seconds': 39.0, 'stream_metrics': {'drivers': {'input_rows': 0}, 'laps': {'input_rows': 0}, 'meetings': {'input_rows': 0}, 'pit': {'input_rows': 0}, 'race_control': {'input_rows': 0}, 'sessions': {'input_rows': 0}, 'stints': {'input_rows': 0}, 'weather': {'input_rows': 0}}}
OK   la corrida terminó en SUCCESS
OK   filas = manifiesto (última línea por archivo)
OK   filas de cada archivo = su record_count
OK   filas de cada clave = su record_count
OK   _source_file distintos = archivos del manifiesto
OK   sin archivos huérfanos (_source_file fuera del manifiesto)
OK   sin filas rescatadas
OK   session_key / season coinciden con la ruta
OK   linaje completo (CA-05)
OK   métricas de cada stream = filas nuevas del manifiesto
OK   es una corrida distinta de la anterior
OK   conteos = anteriores + filas nuevas del manifiesto (CA-06)
OK   sin commit de datos nuevo en las tablas sin filas nuevas
