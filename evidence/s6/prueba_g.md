# Prueba G: cron programado y corridas manuales sin trabajo (2026-12-29)

Resultado en una línea: el cron del martes **no disparó** y sigue sin verificar; cuatro corridas
manuales reales desde `main` terminaron en verde sin extraer nada y con el job salteado, y la última
(#16) ejerció por fin la rama de `seasons` vacío (`--current-seasons`, temporada 2026).

## El cron del martes 12:07 UTC

Se esperaba la corrida programada, desde `main`, con `--current-seasons` (2026) y sin sesiones
nuevas desde la carga de la prueba F.

**No disparó.** A las ~13:00 UTC, casi 53 minutos después de la hora, la API pública de GitHub no
listaba ninguna corrida con evento `schedule` (ni en `ingest` ni en otro workflow). Un vigía miró
durante tres ventanas de 30 minutos y no vio nada.

Lo que se comprobó para descartar una configuración equivocada:

- `ingest.yml` en `main` tiene `cron: "7 12 * * 2"` (UTC; el 2 es martes).
- `main` es la rama por defecto; el workflow figura `active`; el repositorio no está archivado ni
  deshabilitado.
- Es la primera vez que el repositorio tiene un `schedule`: el merge a `main` fue el 28/12 a las
  13:12 UTC, así que este martes es el primer horario posible.

GitHub documenta que las programadas pueden demorarse o descartarse con carga alta, sobre todo cerca
de la hora en punto. Con estos datos no se distingue una demora larga de una corrida descartada.

## Corridas manuales desde `main`

Todas sin `dry_run` (el log dice `"dry_run": false`), `force` ni `run_databricks`, y con 1 solicitud
a la API (el catálogo `sessions`, sin cambios):

| Corrida | Commit | Temporada en el log | Pares omitidos | `run-job` | `token` |
|---|---|---|---|---|---|
| #12 (12:57 UTC) | `f4b91ee` | 2024 | 145 | `skipped` | `success` |
| #14 (13:29) | `d7555fb` | 2024 | 145 | `skipped` | `success` |
| #15 (13:40) | `d7555fb` | 2024 | 145 | `skipped` | `success` |
| #16 (14:05) | `f3dc278` | **2026** | 139 | `skipped` | `success` |

La #13 (13:28) se canceló a mano tras 5 minutos en cola sin conseguir runner: 0 pasos ejecutados,
no subió nada. La #14 esperó en el grupo de concurrencia `ingest` a que la #13 liberara el lugar.

En las tres que se miraron en la página de la corrida (#12, #14 y #16), el resumen del paso
«Decisión sobre el job» dice «Sin archivos de sesión nuevos: no se dispara el job (SPEC-002 CA-01)»,
un mensaje que sólo sale fuera de `dry_run`.

Después de las corridas, el manifiesto del volumen es **idéntico byte a byte** al de antes (440
líneas, mismo sha256; comparado tras la #12, tras la #14 y tras la #15 y la #16): no se extrajo
ninguna sesión. La última corrida de `pitwall_job` sigue siendo la de la carga de 2026 (28/12,
12:40 UTC): ninguna de estas la disparó.

## Por qué las tres primeras usaron 2024

`seasons` tenía `default: "2024"`. Las corridas #12, #14 y #15 usaron 2024, y en la #14 quien la lanzó
dejó el campo vacío; de las otras no se registró qué se escribió. Un commit posterior a esas corridas
(`f3dc278`, en `main`) cambió el `default` a vacío, y la #16 usó el año en curso.

Es coherente con que GitHub reemplace un campo en blanco por el `default` en `workflow_dispatch`,
pero no lo demuestra: no encontré documentación oficial que diga qué envía un campo vacío. Lo que sí
se descartó es un error del script: la lógica del paso «Extraer», reproducida en local, convierte un
valor vacío (o un espacio) en `--current-seasons`.

## Qué prueba y qué no

- **Prueba**, en Actions y fuera de `dry_run`, que una corrida sin archivos de sesión nuevos termina
  en verde, no dispara el job y pasa el control del token (SPEC-002 CA-01), tanto con una temporada
  explícita (#12, #14, #15) como con `--current-seasons` (#16).
- **No prueba el disparador programado**: todas las corridas fueron manuales. El próximo horario es
  el martes 05/01/2027 12:07 UTC.
- En una corrida programada no hay `inputs`; que `inputs.seasons` quede vacío y dé
  `--current-seasons` es lo que el workflow espera, pero no se vio todavía en una corrida programada.
