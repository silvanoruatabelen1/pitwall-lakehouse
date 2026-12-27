# Prueba B: falla inducida en gold (2026-12-27)

Código: rama `s6-orquestacion` en el commit `bba506c`, con el CI en verde antes de desplegar.

## Antes de la prueba

- Deploy: 2 archivos subidos (`gold.py` y `quality.py`), 0 recursos cambiados. El plan antes y
  después da 0 cambios y 4 sin cambios: ya no aparece la diferencia permanente de `silver`
  (`disable_auto_optimization`, que la API no guarda en una tarea de pipeline).
- `bundle run pitwall_job --only quality`: `SUCCESS`, 181 controles, 0 errores, las mismas 4
  advertencias de Silver que en la prueba A. Primera ejecución de los controles nuevos con datos
  reales:
  - Las 1 646 paradas de Silver están una sola vez en `fct_pit_loss`; las 48 carreras terminadas
    están en `pit_loss_coverage` y las 48 tienen vueltas en `fct_clean_laps`.
  - Cuarentena: 0 filas en las 8 tablas, por lo que la advertencia nueva no se dispara.
  - Vueltas limpias por carrera: de 56,7 % (928 vueltas de Silver) a 96,0 % (1 237), mediana 88,5 %.

## La prueba

`databricks bundle run pitwall_job --only "gold+" --params inject_failure=gold`. `--only "gold+"`
corre gold y lo que depende de gold (quality); bronze y silver quedan fuera de esta corrida parcial.

| Qué | Resultado |
|---|---|
| gold | `FAILED`, intento 0: un solo intento (`max_retries: 0`), 15 s |
| Causa | `TABLE_OR_VIEW_NOT_FOUND` de la consulta inyectada, antes de cualquier `CREATE OR REPLACE` |
| quality | `SKIPPED` / `UPSTREAM_FAILED`: no se ejecutó; 0 filas en `run_report` para esa corrida |
| bronze y silver | `SKIPPED` / `DISABLED`: "not selected in the partial run" |
| job | `INTERNAL_ERROR` / `FAILED` |
| `databricks bundle run` | **código de salida 1** (`failed to reach TERMINATED or SKIPPED, got INTERNAL_ERROR: Task gold failed ... This caused all downstream tasks to get skipped`) |
| Gold | las 8 tablas idénticas a la foto previa (fila por fila, todas las celdas exactas) |
| Silver | las 16 tablas con el mismo conteo y hash que antes |

Hora de la falla: 18:15:12 (UTC-3) según la API de Databricks. El reloj de esta máquina marcó
18:12:12: hay unos 3 minutos entre los dos relojes, sin investigar. Correo de aviso: pendiente (lo
confirma Belén con una captura).

## A tener en cuenta

- La falla inducida prueba el aislamiento de gold y que no se publique un reporte tras ella. No
  prueba reintentos de bronze o silver, ni el orden completo de las cuatro tareas.
- `bundle run` imprime el traceback completo, con la ruta del workspace (incluye el usuario). En
  Actions el usuario se enmascara antes (`::add-mask::`), y el host es un secreto del repositorio.
