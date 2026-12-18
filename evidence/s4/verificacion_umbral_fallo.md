| Tabla | Bronze | Reempl. | Silver | Cuarentena | Superseded | Idénticas | Repetidas |
|---|---|---|---|---|---|---|---|
| meetings | 50 | 0 | 50 | 0 | 0 | 0 | 0 |
| sessions | 48 | 0 | 48 | 0 | 0 | 0 | 0 |
| drivers | 958 | 0 | 958 | 0 | 0 | 0 | 0 |
| laps | 52894 | 0 | 52894 | 0 | 0 | 0 | 0 |
| stints | 2627 | 0 | 2627 | 0 | 0 | 0 | 0 |
| pit_stops | 1646 | 0 | 1646 | 0 | 0 | 0 | 0 |
| race_control | 4390 | 0 | 4390 | 0 | 0 | 0 | 0 |
| weather | 7450 | 0 | 7450 | 0 | 0 | 0 | 0 |

Job: {'run_id': 49992745373028, 'result': 'FAILED', 'attempts_by_task': {'bronze': 1, 'silver': 2}, 'tasks': {'bronze': 'SUCCESS', 'silver': 'FAILED'}}

| Dataset | Expectativa | Aprobadas | Falladas |
|---|---|---|---|
| pitwall.silver.checked_drivers | DQ_tolerancia_de_cuarentena | None | 1 |
| pitwall.silver.checked_meetings | DQ_tolerancia_de_cuarentena | None | 1 |
| pitwall.silver.checked_pit_stops | DQ_tolerancia_de_cuarentena | None | 1 |
| pitwall.silver.checked_race_control | DQ_tolerancia_de_cuarentena | None | 1 |
| pitwall.silver.checked_sessions | DQ_tolerancia_de_cuarentena | None | 1 |
| pitwall.silver.checked_stints | DQ_tolerancia_de_cuarentena | None | 1 |
| pitwall.silver.checked_weather | DQ_tolerancia_de_cuarentena | None | 1 |

FALLA el job terminó en SUCCESS
OK   meetings: sin claves repetidas ni nulas en Silver
OK   meetings: Bronze = reemplazada + Silver + cuarentena + superseded + duplicado
OK   meetings: Silver y cuarentena coinciden con el cálculo independiente
OK   meetings: dq_extractions coincide con Bronze
OK   meetings: linaje completo y toda fila en cuarentena con su regla
OK   sessions: sin claves repetidas ni nulas en Silver
OK   sessions: Bronze = reemplazada + Silver + cuarentena + superseded + duplicado
OK   sessions: Silver y cuarentena coinciden con el cálculo independiente
OK   sessions: dq_extractions coincide con Bronze
OK   sessions: linaje completo y toda fila en cuarentena con su regla
OK   drivers: sin claves repetidas ni nulas en Silver
OK   drivers: Bronze = reemplazada + Silver + cuarentena + superseded + duplicado
OK   drivers: Silver y cuarentena coinciden con el cálculo independiente
OK   drivers: dq_extractions coincide con Bronze
OK   drivers: linaje completo y toda fila en cuarentena con su regla
OK   laps: sin claves repetidas ni nulas en Silver
OK   laps: Bronze = reemplazada + Silver + cuarentena + superseded + duplicado
OK   laps: Silver y cuarentena coinciden con el cálculo independiente
OK   laps: dq_extractions coincide con Bronze
OK   laps: linaje completo y toda fila en cuarentena con su regla
OK   stints: sin claves repetidas ni nulas en Silver
OK   stints: Bronze = reemplazada + Silver + cuarentena + superseded + duplicado
OK   stints: Silver y cuarentena coinciden con el cálculo independiente
OK   stints: dq_extractions coincide con Bronze
OK   stints: linaje completo y toda fila en cuarentena con su regla
OK   pit_stops: sin claves repetidas ni nulas en Silver
OK   pit_stops: Bronze = reemplazada + Silver + cuarentena + superseded + duplicado
OK   pit_stops: Silver y cuarentena coinciden con el cálculo independiente
OK   pit_stops: dq_extractions coincide con Bronze
OK   pit_stops: linaje completo y toda fila en cuarentena con su regla
OK   race_control: sin claves repetidas ni nulas en Silver
OK   race_control: Bronze = reemplazada + Silver + cuarentena + superseded + duplicado
OK   race_control: Silver y cuarentena coinciden con el cálculo independiente
OK   race_control: dq_extractions coincide con Bronze
OK   race_control: linaje completo y toda fila en cuarentena con su regla
OK   weather: sin claves repetidas ni nulas en Silver
OK   weather: Bronze = reemplazada + Silver + cuarentena + superseded + duplicado
OK   weather: Silver y cuarentena coinciden con el cálculo independiente
OK   weather: dq_extractions coincide con Bronze
OK   weather: linaje completo y toda fila en cuarentena con su regla
OK   hay métricas de expectativas
OK   es una corrida distinta de la anterior
OK   conteos iguales a los de la corrida anterior (CA-06)
