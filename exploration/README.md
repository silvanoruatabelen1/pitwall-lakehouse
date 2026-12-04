# Exploración de OpenF1 (Sprint 1)

Herramientas para medir la fuente y escribir el [contrato de datos](../docs/data_contract.md). No son el extractor de SPEC-001, que todavía no existe. Lo único de `ingestion/` hasta ahora es `openf1_urls.py` (plantillas de URL y clasificación de respuestas, con su [test de contrato del 404](../tests/test_openf1_urls.py)); el cliente de esta carpeta no lo usa.

Al reejecutar `run_s1.py` se reescriben `evidence/s1/`, las fixtures y las tablas de campos del contrato (ver [ADR-001](../docs/decisions/ADR-001-exploracion-openf1.md)). Con Python 3.11 los tamaños gzip de T6 se miden con la versión del CI; con otra versión pueden variar unos pocos por ciento.

| Archivo | Responsabilidad |
|---|---|
| `openf1_client.py` | E/S: una solicitud cada 2,5 s como máximo, reintentos y caché |
| `profiling.py` | Funciones puras de perfilado |
| `spec.py` | Claves, tipos de las SPEC y campos documentados |
| `run_s1.py` | T1 a T6: descarga, perfila y escribe `evidence/s1/`, las tablas de campos del contrato y las fixtures de `tests/fixtures/openf1/` (recortes de datos y las dos respuestas 404 de [su README](../tests/fixtures/openf1/README.md)) |
| `snapshot_latest_race.py` | T7: snapshot y comparación |

## Cómo correrlo

`PITWALL_CONTACT` es obligatoria: va en el User-Agent y no se guarda en ningún archivo.

```powershell
$env:PITWALL_CONTACT = "<forma de contacto>"
python -m exploration.run_s1
```

La caché vive en `.cache/openf1/` (ignorada por Git): cuerpo crudo, estado, cabeceras y fecha de cada URL, más un registro de intentos en `_requests.jsonl`. Reejecutar no llama a la API.

## Snapshots (T7)

El snapshot guardado (`session_key=11428`) se tomó unas 43 h después de la carrera. Compararlo mide estabilidad posterior a ese momento:

```powershell
$env:PITWALL_CONTACT = "<forma de contacto>"
python -m exploration.snapshot_latest_race --session-key 11428
```

Para el supuesto de 24 h hace falta un snapshot temprano de la carrera del 06/12/2026 (fin programado 15:00 UTC; la ventana en vivo dura 30 minutos más) y otro 24 h después, con `--session-key 11436` en ambos.

Cada corrida genera un manifiesto y, si ya había uno de esa sesión, compara contra el más reciente en `t7_comparacion_*.md`. No está programado con cron a propósito: es una medición puntual.

## Criterios de aceptación del Sprint 1

| Id | Criterio |
|---|---|
| S1-CA-01 | Contrato por endpoint sobre la muestra |
| S1-CA-02 | Cada `[SUPUESTO]` de SPEC-001 y SPEC-003 queda confirmado, corregido o no determinado |
| S1-CA-03 | Límite de tasa registrado sin superarlo (la cifra de 30 por minuto está citada y su fuente por confirmar); backfill estimado |
| S1-CA-04 | Reproducibilidad medida |
| S1-CA-05 | Snapshot T0 guardado y script listo para repetirlo |
| S1-CA-06 | Acceso saliente desde serverless probado y archivado |
| S1-CA-07 | pytest y CI en verde, sin secretos ni datos crudos en el repositorio |

Datos de [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0.
