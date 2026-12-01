# Exploración de OpenF1 (Sprint 1)

Herramientas para medir la fuente y escribir el [contrato de datos](../docs/data_contract.md). No son el extractor de SPEC-001.

| Archivo | Responsabilidad |
|---|---|
| `openf1_client.py` | E/S: una solicitud cada 2,5 s como máximo, reintentos y caché |
| `profiling.py` | Funciones puras de perfilado |
| `spec.py` | Claves, tipos de las SPEC y campos documentados |
| `run_s1.py` | T1 a T6: descarga, perfila y escribe `evidence/s1/` |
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
| S1-CA-03 | Límite de tasa documentado sin superarlo; backfill estimado |
| S1-CA-04 | Reproducibilidad medida |
| S1-CA-05 | Snapshot T0 guardado y script listo para repetirlo |
| S1-CA-06 | Acceso saliente desde serverless probado y archivado |
| S1-CA-07 | pytest y CI en verde, sin secretos ni datos crudos en el repositorio |

Datos de [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0.
