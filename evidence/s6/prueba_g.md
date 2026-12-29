# Prueba G: cron programado y corrida sin trabajo (2026-12-29)

Resultado en una línea: el cron del martes **no disparó** (queda sin verificar) y una corrida
manual desde `main`, real y sin trabajo, se comportó como la spec pide, pero con `seasons=2024` y
no con el campo vacío.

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

## Corrida manual desde `main` (`ingest` #12, ~12:58 UTC)

Disparada a mano desde `main`, sin `dry_run`, `force` ni `run_databricks`. **El campo `seasons`
quedó con su valor por defecto (2024), no vacío**: el log del paso «Extraer» muestra
`catalog_unchanged` de `sessions` para la temporada 2024 y 145 pares omitidos por ya extraídos
(con `--current-seasons` serían los de 2026: 139 omitidos en el dry-run local).

| Qué | Resultado |
|---|---|
| `extract` | `success`, 11 s. Log: `dry_run: false`, 1 solicitud (el catálogo, sin cambios), 145 omitidos. El resumen del paso «Decisión sobre el job» dice «Sin archivos de sesión nuevos: no se dispara el job (SPEC-002 CA-01)», un mensaje que sólo sale fuera de `dry_run`. |
| `run-job` | `skipped` |
| `token` | `success`, 12 s, paso «Vencimiento del token» incluido |
| Manifiesto del volumen | Idéntico byte a byte al de antes (440 líneas, mismo sha256): no se extrajo ninguna sesión. |
| Databricks | La última corrida de `pitwall_job` sigue siendo la de la carga de 2026 (28/12, 12:40 UTC): ninguna posterior. |

## Qué prueba y qué no

- **Prueba** que una corrida real de Actions sin archivos de sesión nuevos termina en verde, no
  dispara el job y pasa el control del token (la rama de SPEC-002 CA-01 que faltaba ver, además del
  salto por `dry_run` de una corrida anterior).
- **No prueba el disparador programado**: la corrida fue manual. Ese disparador sólo se verifica
  cuando GitHub lo dispare; el próximo horario es el martes 05/01/2027 12:07 UTC.
- **No prueba la rama de `seasons` vacío (`--current-seasons`) en Actions**, porque el campo no
  estaba vacío. Esa rama sí se probó en local con `--dry-run` contra la API real (1 solicitud,
  catálogo sin cambios, 139 omitidos, código de salida 0) y por tests con mocks.
  Falta una corrida de Actions con `seasons` vacío.
