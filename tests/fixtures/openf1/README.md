# Fixtures de OpenF1

Recortes de respuestas reales (máximo 50 filas por endpoint), generados por `exploration/run_s1.py` para tests offline: `meetings`, `sessions`, `drivers`, `laps`, `stints`, `pit`, `race_control` y `weather`. No son datos completos.

Además, dos respuestas 404 completas y reales para el test de contrato de SPEC-001 (CA-07), en `tests/test_openf1_urls.py`:

| Archivo | Consulta | Qué fija |
|---|---|---|
| `not_found_empty_pit.json` | `pit?session_key=7787`: consulta válida de una carrera sin filas en `pit` | Un vacío legítimo |
| `not_found_invalid_filter_meetings.json` | `meetings?session_key=9472`: filtro no admitido | Un error del cliente |

Son mensajes de error, no datos de carreras, y tienen el mismo estado, cabeceras y cuerpo: esa igualdad es lo que el test fija.

## Uso y licencia
Datos: [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0 (atribución, uso no comercial y compartir igual). Se modificaron: son recortes. El alcance de esa licencia sobre los datos que sirve la API no es explícito y se aplica la lectura más restrictiva ([contrato de datos](../../../docs/data_contract.md#licencia-y-uso-de-los-datos)).

Si estos recortes reales se mantienen o se reemplazan por sintéticos está sin decidir: [ADR-003](../../../docs/decisions/ADR-003-fixtures-y-licencia-de-datos.md). La licencia del código del repositorio tampoco está elegida y no hay archivo `LICENSE`.
