# Prueba G: primer cron programado (2026-12-29): sin resultado

## Qué se esperaba

La corrida programada del martes 12:07 UTC, desde `main`, con `--current-seasons` (2026) y sin
sesiones nuevas desde la carga de la prueba F: `extract` en `success` sin archivos de sesión,
`run-job` salteado, `token` en `success`, manifiesto sin cambios y ninguna corrida nueva de
`pitwall_job`.

## Qué pasó

**El cron no disparó en los primeros 45 minutos.** A las 12:50 UTC (43 minutos después de la hora)
la API pública de GitHub no listaba ninguna corrida con evento `schedule`; la última corrida de
cualquier workflow era el `ci` del push de `s6-cierre` de las 11:52 UTC. Un vigía miró durante
tres ventanas de 30 minutos y no vio nada.

Lo que se comprobó para descartar una configuración equivocada:

- `ingest.yml` en `main` tiene `cron: "7 12 * * 2"` (UTC; el 2 es martes).
- `main` es la rama por defecto; el workflow figura `active`; el repositorio no está archivado ni
  deshabilitado.
- Es la primera vez que el repositorio tiene un `schedule`: el merge a `main` fue el 28/12 a las
  13:12 UTC, así que este martes es el primer horario posible.

GitHub documenta que las programadas pueden demorarse o descartarse con carga alta, sobre todo cerca
de la hora en punto. Con estos datos no se distingue una demora larga de una corrida descartada.

## Qué sí se vio antes, sin ser esta prueba

- `python -m ingestion.run --current-seasons --dry-run` en local, contra la API real: 1 solicitud
  (el catálogo, sin cambios), 0 pares planificados, 139 omitidos por estar ya extraídos, código de
  salida 0. Es lo que debería hacer la corrida programada: sin archivos de sesión nuevos.
- En la última corrida de `ingest` en `dry_run` de la rama (la que precede a la prueba D),
  `extract` y `token` quedaron en `success` y `run-job` en `skipped`. **No se vio** todavía el salto
  de `run-job` por `session_files` igual a 0 en una corrida sin `dry_run`: esa rama de la condición
  no corrió contra Actions.

## Qué queda sin verificar

1. Que GitHub dispare el cron. Sólo se verifica cuando dispare: el próximo horario es el martes
   05/01/2027 12:07 UTC.
2. La condición de `run-job` con 0 archivos de sesión nuevos y sin `dry_run`. Se puede comprobar
   antes con un `workflow_dispatch` desde `main` con `seasons` vacío y sin `dry_run`, `force` ni
   `run_databricks`: ejercita la misma ruta (`--current-seasons`, sin trabajo, job salteado) pero
   **no** el disparador programado.
