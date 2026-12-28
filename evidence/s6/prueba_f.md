# Prueba F: carga de la temporada 2026 antes del merge (2026-12-28)

**Por qué antes del merge.** Con el cron en `main`, `--current-seasons` pediría de golpe toda la
temporada 2026 el primer martes y dispararía el job sin relevar los tipos. Se carga una vez, a mano,
con el relevamiento hecho.

## Línea base

Antes de extraer: copia del volumen fuera del repo (301 archivos, 2,2 MB, cada archivo del
manifiesto con el tamaño que dice y sin huérfanos), copia del manifiesto (300 líneas `SUCCEEDED`,
2024: 154, 2025: 146) y una foto de Bronze (filas por archivo), Silver (por tabla y por sesión) y
Gold (fila por fila). Un `--dry-run` previo planificó 140 pares (23 carreras × 6 endpoints + 2
catálogos) y no escribió nada.

## Extracción

Corrida de `ingest` disparada a mano desde `main` (su workflow sólo extrae: no tiene `run-job`),
`seasons=2026`, `dry_run=false`, `force=false`. Duró unos 6 minutos y terminó en `success`.

- Manifiesto: **140 líneas nuevas, todas `SUCCEEDED`**, una sola corrida, sin pares `FAILED` ni
  `EMPTY` ni archivos vacíos. Las 300 líneas anteriores, intactas byte a byte; los 300 archivos de la
  copia conservan su tamaño.
- 23 carreras con sus 6 endpoints y los catálogos `sessions` (25 filas) y `meetings` (27). Las 2
  sesiones del catálogo que no se extrajeron son Sakhir y Jeddah, con `is_cancelled: true`.
- Se usó el extractor de `main` (anterior a S6). El formato de archivos y manifiesto es el mismo.

## Relevamiento de tipos ([informe completo](tipos_2026.md))

2026 frente a 2024 y a 2025, cada uno por separado: **sin campos nuevos y sin campos que
desaparezcan**. Tres hallazgos, que frenaron la corrida del job hasta confirmarlos:

| Hallazgo | Detalle | Resultado |
|---|---|---|
| Tipos mezclados | `laps.lap_duration`: 3 enteros (80, 81 y 111 s) de 26 807 valores; `laps.duration_sector_2`: 2 enteros (33 s) de 26 814. Los 5, en la sesión 11404 (Ciudad de México). En 2024 y 2025 eran todos decimales. | Bronze los guarda como `DOUBLE`: entraron como `81.0`, `111.0`, `80.0` y `33.0`, con `_rescued_data` nulo. |
| `drivers.country_code` | Texto en 2024; nulo en las 506 filas de 2026 (también en 2025). | Sin efecto: Silver lo excluye por obsoleto. |
| Catálogo | Sin cambios de campos. | Sin efecto. |

Antes de correr el job se comprobó en el runtime de Databricks, con una consulta que no toca tablas
(`from_json`, el mismo parser JSON), que un entero en una columna `double` se lee sin registro
corrupto y que un texto en esa columna sí lo produce.

## Corrida de `pitwall_job` (completo)

`databricks bundle run pitwall_job`, sin parámetros: `SUCCESS`, código de salida 0, 330 s, todas las
tareas al primer intento (bronze 96 s, silver 111 s, gold 52 s, quality 60 s). Antes: `bundle
validate` OK y `bundle plan` con 0 cambios, y nada de lo que sube el bundle había cambiado desde el
último deploy verificado.

## Verificaciones

| Qué | Resultado |
|---|---|
| Bronze, filas de 2026 | Coinciden con el `record_count` del manifiesto en los 8 endpoints (506, 26 907, 27, 940, 4 172, 25, 1 445, 3 826). |
| `_rescued_data` | Vacío en las filas de 2026 de las 8 tablas, y también en las de 2024 y 2025. |
| Los 5 enteros | Bronze y Silver, tipo `DOUBLE`: 81,0 / 111,0 / 80,0 (`lap_duration`) y 33,0 / 33,0 (`duration_sector_2`). |
| `model_params`, `agg_pit_loss` | Idénticas fila por fila (`agg_pit_loss` queda en 24 circuitos: sólo toma las temporadas de `model_params`). |
| 2024 y 2025 en las tablas de hechos | `race_control_periods` (+48 filas), `fct_clean_laps` (+22 581), `fct_pit_loss` (+940), `pit_loss_coverage` (+23): todas las filas nuevas son de 2026 y las previas, exactas. |
| `agg_degradation` | +51 filas, todas de 2026. En las previas, 22 celdas de 4 columnas (pendientes y desvíos) no son bit a bit iguales: diferencia máxima 4,4e-16 (relativa 1,7e-15), ruido de coma flotante. |
| `dim_circuit` | 24 → 26 circuitos. En los 21 que repiten en 2026 cambian sólo `races`, `seasons` y `last_season`. |
| Silver | Ninguna sesión previa cambió; `meetings` de años anteriores, con el mismo hash. 23 sesiones nuevas por tabla (25 en `sessions`, con las 2 canceladas). |
| Bronze | +23 archivos por endpoint de sesión y +1 por catálogo, todos de 2026; ninguno desaparece ni cambia. |
| Identidad Bronze = Silver + cuarentena + descartes | Cierra en las 8 tablas. Los descartes siguen siendo los de la prueba D: 2026 no agrega ninguno. |
| Quality | **204 controles, 0 errores, 5 advertencias** (181 + 23 de vueltas limpias por carrera). |

## Advertencias de quality

| Control | Antes | Ahora |
|---|---|---|
| DQ-03, duración fuera de 60 a 200 s | 186 | 384 |
| DQ-04, compuesto desconocido | 2 | 3 |
| DQ-05, rango de vueltas vacío | 25 | 31 |
| DQ-05, solapamiento | 1 | 1 |
| Cuarentena con filas (**nueva**) | 0 | 2 en `race_control` (DQ-02) |

- **Cuarentena:** las 2 filas son copias del mensaje `SESSION STARTED` de la sesión 11404, con la
  misma fecha y hash y distinto `lap_number` (nulo y 1). Misma clave y contenido distinto: no se
  elige una al azar, van las dos a cuarentena. Son 2 de 4 172, muy por debajo del 1 % de tolerancia.
  Es la primera vez que el aviso de cuarentena se dispara con datos reales.
- **DQ-03:** vueltas con duración nula, 86 en 2024 (23 carreras), 54 en 2025 y 100 en 2026
  (23 carreras); vueltas de más de 200 s, 36 en 2024 (3 carreras), 10 en 2025 y 98 en 2026 (8
  carreras). No se investigó la causa de las vueltas largas de 2026.

## Datos de origen a tener presente

El circuito 12 de 2026 es «Bahrain Grand Prix» en Kuala Lumpur (4 de octubre): la sesión y la
reunión de OpenF1 coinciden, así que `dim_circuit` lo muestra con ese nombre y ese país. No se
corrigió.

## Qué no cubre

- Que el primer cron tras el merge no encuentre nada pendiente y no dispare el job: eso es la
  prueba G.
- La extracción se hizo con el extractor de `main`, no con el de la rama, y el job se corrió desde
  la máquina local, no desde Actions.
