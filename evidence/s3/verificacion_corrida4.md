Corrida 4: primera carga incremental (146 archivos de 2025 sobre los 146 de 2024), 1 intento. `python exploration/s3_verify.py --profile pitwall --label corrida4 --compare evidence/s3/verificacion_corrida3.json`. La columna «Filas nuevas» es la diferencia con la corrida 3.

| Tabla | Filas | Esperadas | Archivos | Rescatadas | Linaje nulo | Ruta ≠ | Versión | Filas nuevas |
|---|---|---|---|---|---|---|---|---|
| drivers | 958 | 958 | 48 | 0 | 0 | 0 | 3 | 479 |
| laps | 52894 | 52894 | 48 | 0 | 0 | 0 | 3 | 26265 |
| meetings | 50 | 50 | 2 | 0 | 0 | 0 | 2 | 25 |
| pit | 1646 | 1646 | 48 | 0 | 0 | 0 | 3 | 821 |
| race_control | 4390 | 4390 | 48 | 0 | 0 | 0 | 3 | 2216 |
| sessions | 48 | 48 | 2 | 0 | 0 | 0 | 2 | 24 |
| stints | 2627 | 2627 | 48 | 0 | 0 | 0 | 3 | 1318 |
| weather | 7450 | 7450 | 48 | 0 | 0 | 0 | 3 | 3760 |

_source_file distintos: 292 (manifiesto: 292); filas esperadas: 70063; corrida: {'run_id': 613780188960957, 'result': 'SUCCESS', 'attempts': 1, 'task_seconds': 100.0, 'stream_metrics': {'drivers': {'input_rows': 479}, 'laps': {'input_rows': 26265}, 'meetings': {'input_rows': 25}, 'pit': {'input_rows': 821}, 'race_control': {'input_rows': 2216}, 'sessions': {'input_rows': 24}, 'stints': {'input_rows': 1318}, 'weather': {'input_rows': 3760}}}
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
