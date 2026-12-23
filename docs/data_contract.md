# Contrato de datos — OpenF1

**Versión:** 0.2 · **Medido:** 01/12/2026 · **Estado:** borrador

Muestra: 10 sesiones (9 carreras y 1 sprint) de 2023 a 2026, elegidas para cubrir casos ([T2](../evidence/s1/t2_muestra.md)). `meetings` y `sessions`: las cuatro temporadas completas. Lo que aquí dice "en la muestra" no está garantizado para las demás sesiones. Los resultados se regeneran con [exploration/](../exploration/README.md).

## 1. Fuente
| Atributo | Valor |
|---|---|
| Proveedor | OpenF1 (proyecto comunitario, no oficial, sin SLA) |
| URL base | `https://api.openf1.org/v1/` |
| Cobertura | 2023 en adelante; en 2026 hay 22 carreras terminadas al 01/12/2026 ([T1](../evidence/s1/t1_sesiones.md)) |
| Autenticación | No requerida para datos históricos. Los datos en vivo (de 30 min antes a 30 min después de una sesión) requieren suscripción (documentación) |
| Límite de tasa | Se cita 3 solicitudes por segundo y 30 por minuto sin autenticación, pero la documentación oficial leída no lo declara (30/11 y relectura del 04/12/2026; en esta parte de la página se leyó un resumen, no el texto). Fuente a confirmar. No se probó superarlo |
| Cabeceras de límite | No se observó `Retry-After` ni `X-RateLimit-*` en respuestas 200 y 404 ([T3](../evidence/s1/t3_extraccion.md)) |
| Ritmo usado | Secuencial, al menos 2,5 s entre solicitudes: 93 intentos, 0 reintentos, máximo 25 en una ventana de 60 s ([T3](../evidence/s1/t3_extraccion.md), registro acumulado) |
| Sin resultados | HTTP 404 con `{"detail": "No results found."}` |
| Licencia | El `LICENSE` del repositorio de OpenF1 es CC BY-NC-SA 4.0 (verificado el 04/12/2026). Su alcance sobre los datos que sirve la API no es explícito: ver [Licencia y uso de los datos](#licencia-y-uso-de-los-datos) |

Fuente de lo marcado como documentación: [openf1.org](https://openf1.org/) y [openf1.org/docs](https://openf1.org/docs/), consultadas el 01/12/2026.

### Licencia y uso de los datos

**Qué está verificado.** El archivo [`LICENSE`](https://github.com/br-g/openf1/blob/main/LICENSE) del repositorio de OpenF1 es Creative Commons Atribución-NoComercial-CompartirIgual 4.0 Internacional (CC BY-NC-SA 4.0), leído el 04/12/2026 (no hay captura ni copia archivada en `evidence/`).

**Qué no está claro.** Ni la documentación ni el README del repositorio fijan términos para los datos que sirve la API, y la licencia se publica con el código del repositorio. No es explícito que alcance a los datos. Mientras no se aclare, este proyecto se comporta como si alcanzara a los datos y a todo lo derivado de ellos, que es la lectura más restrictiva. No es asesoramiento legal.

| Condición | Qué implica aquí | Dónde se cumple |
|---|---|---|
| Atribución | Citar la fuente, enlazar la licencia e indicar si se modificó el material (recortes, agregados, tablas derivadas) | [README](../README.md), pie de cada salida derivada y [README de las fixtures](../tests/fixtures/openf1/README.md) |
| No comercial | Ningún uso comercial de los datos ni de sus derivados. El proyecto es de portfolio, sin fines comerciales; quien lo reutilice con fines comerciales no podría usar esos datos | [Aclaraciones del README](../README.md) |
| Compartir igual | Lo derivado de los datos que se redistribuya debería publicarse con la misma licencia o una compatible | Pendiente de decidir qué se considera derivado (ADR-003) |

**Qué contiene el repositorio de datos de OpenF1:** recortes reales de hasta 50 filas por endpoint en `tests/fixtures/openf1/` (157 KB), agregados y listados en `evidence/s1/`, los valores medidos de este contrato y las salidas de los snapshots. Las respuestas completas están en una caché local que Git ignora.

**Dos decisiones separadas, ninguna tomada:**
1. Si las fixtures reales se mantienen con atribución y aviso de uso no comercial, o se reemplazan por sintéticas. Propuesta con ventajas y riesgos de cada una, sin decisión: [ADR-003](decisions/ADR-003-fixtures-y-licencia-de-datos.md).
2. La licencia del código del repositorio. Todavía no se eligió y no hay archivo `LICENSE`, de modo que por ahora nadie tiene permiso expreso para reutilizar el código. Es independiente de la anterior: la licencia del código no cambia la de los datos. Si las fixtures reales se mantienen, su directorio llevará su propio aviso con cualquier licencia de código.

## 2. Resumen por endpoint

Filas y tamaños: promedio por carrera sobre las 9 carreras ([T6](../evidence/s1/t6_volumetria.md); el de `pit` incluye la carrera sin datos). Duplicados sobre toda la muestra ([T4](../evidence/s1/t4_perfil.md)).

| Endpoint | Granularidad (una fila es...) | Clave natural | Duplicados | Filas | Bytes crudos | Bytes JSONL gzip |
|---|---|---|---|---|---|---|
| meetings | un gran premio o test | `meeting_key` | 0 de 101 | 24–27 por temporada | — | — |
| sessions | una sesión | `session_key` | 0 de 495 | 118–131 por temporada | — | — |
| drivers | un piloto en una sesión | `session_key, driver_number` | 0 de 204 | 20 | 8278 | 1528 |
| laps | una vuelta registrada de un piloto | `session_key, driver_number, lap_number` | 0 de 9926 | 1061 | 506315 | 36775 |
| stints | un tramo con un juego de neumáticos | `session_key, driver_number, stint_number` | 0 de 681 | 73 | 10749 | 600 |
| pit | un paso por el carril de boxes | `session_key, driver_number, lap_number` | 0 de 404 | 45 | 8070 | 885 |
| race_control | un mensaje | `session_key, date, message` | 0 de 1023 | 111 | 28284 | 2232 |
| weather | una medición | `session_key, date` | 0 de 1659 | 175 | 37667 | 2633 |

No hubo campos fuera de la documentación ni campos documentados ausentes. Todos los campos que nombra SPEC-003 están presentes y los tipos que declara su diagrama coinciden.

## 3. Contrato por endpoint

Las tablas de campos las genera `exploration/run_s1.py`. "Tipo SPEC-003" es el declarado en su diagrama; "—" significa que la SPEC no declara tipo. Las reglas DQ-01 a DQ-06 son de SPEC-003; DQ-07 en adelante son **propuestas de este contrato**. Atención: SPEC-003 v0.2 también define una DQ-07 (cobertura de `pit` por carrera), que corresponde a la **DQ-10** de este contrato; las numeraciones de DQ-07 en adelante no coinciden y están por unificar. Mientras tanto, en este documento DQ-07 es la regla de huecos en `lap_number`.

### meetings
Se consulta por `year` o `meeting_key`; con `session_key` responde 404. DQ-01 (clave no nula), DQ-02 (única).

<!-- campos:meetings -->
| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `circuit_image` | str | 0.0 | — | — |
| `circuit_info_url` | str | 0.0 | — | — |
| `circuit_key` | int | 0.0 | — | — |
| `circuit_short_name` | str | 0.0 | string | sí |
| `circuit_type` | str | 0.0 | — | — |
| `country_code` | str | 0.0 | — | — |
| `country_flag` | str | 0.0 | — | — |
| `country_key` | int | 0.0 | — | — |
| `country_name` | str | 0.0 | — | — |
| `date_end` | str | 0.0 | — | — |
| `date_start` | str | 0.0 | — | — |
| `gmt_offset` | str | 0.0 | — | — |
| `is_cancelled` | bool | 0.0 | — | — |
| `location` | str | 0.0 | — | — |
| `meeting_key` | int | 0.0 | int | sí |
| `meeting_name` | str | 0.0 | — | — |
| `meeting_official_name` | str | 0.0 | — | — |
| `year` | int | 0.0 | int | sí |
<!-- fin:meetings -->

### sessions
Carrera = `session_name = 'Race'` e `is_cancelled = false`; `session_type = 'Race'` incluye sprints. DQ-01, DQ-02.

<!-- campos:sessions -->
| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `circuit_key` | int | 0.0 | — | — |
| `circuit_short_name` | str | 0.0 | — | — |
| `country_code` | str | 0.0 | — | — |
| `country_key` | int | 0.0 | — | — |
| `country_name` | str | 0.0 | — | — |
| `date_end` | str | 0.0 | — | — |
| `date_start` | str | 0.0 | — | — |
| `gmt_offset` | str | 0.0 | — | — |
| `is_cancelled` | bool | 0.0 | — | — |
| `location` | str | 0.0 | — | — |
| `meeting_key` | int | 0.0 | int | sí |
| `session_key` | int | 0.0 | int | sí |
| `session_name` | str | 0.0 | — | — |
| `session_type` | str | 0.0 | string | sí |
| `year` | int | 0.0 | — | — |
<!-- fin:sessions -->

### drivers
DQ-01, DQ-02. `country_code` está obsoleto según la documentación y no se propone para Silver.

<!-- campos:drivers -->
| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `broadcast_name` | str | 0.0 | — | — |
| `country_code` | str | 41.18 | — | — |
| `driver_number` | int | 0.0 | int | sí |
| `first_name` | str | 0.0 | — | — |
| `full_name` | str | 0.0 | — | — |
| `headshot_url` | str | 2.94 | — | — |
| `last_name` | str | 0.0 | — | — |
| `meeting_key` | int | 0.0 | — | — |
| `name_acronym` | str | 0.0 | — | — |
| `session_key` | int | 0.0 | int | sí |
| `team_colour` | str | 0.0 | — | — |
| `team_name` | str | 0.0 | string | sí |
<!-- fin:drivers -->

### laps
DQ-01, DQ-02, DQ-03 (advertencia: 102 duraciones fuera de 60–200 s y 48 nulas en la muestra), DQ-06 (0 huérfanas). Propuestas: **DQ-07** huecos en `lap_number` por piloto (advertencia); **DQ-08** última fila de un piloto sin `lap_duration`: se conserva y no cuenta como vuelta completada.

<!-- campos:laps -->
| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `date_start` | str | 0.07 | — | — |
| `driver_number` | int | 0.0 | int | sí |
| `duration_sector_1` | float | 1.06 | — | — |
| `duration_sector_2` | float | 0.42 | — | — |
| `duration_sector_3` | float | 1.1 | — | — |
| `i1_speed` | int | 16.29 | — | — |
| `i2_speed` | int | 0.41 | — | — |
| `is_pit_out_lap` | bool | 0.0 | boolean | sí |
| `lap_duration` | float | 0.48 | double | sí |
| `lap_number` | int | 0.0 | int | sí |
| `meeting_key` | int | 0.0 | — | — |
| `segments_sector_1` | list | 0.09 | — | — |
| `segments_sector_2` | list | 0.16 | — | — |
| `segments_sector_3` | list | 0.21 | — | — |
| `session_key` | int | 0.0 | int | sí |
| `st_speed` | int | 8.49 | — | — |
<!-- fin:laps -->

### stints
DQ-01, DQ-02, DQ-04 (sólo aparecieron SOFT, MEDIUM, HARD, INTERMEDIATE y WET), DQ-05 (0 solapamientos).

<!-- campos:stints -->
| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `compound` | str | 0.0 | string | sí |
| `driver_number` | int | 0.0 | int | sí |
| `lap_end` | int | 0.0 | int | sí |
| `lap_start` | int | 0.0 | int | sí |
| `meeting_key` | int | 0.0 | — | — |
| `session_key` | int | 0.0 | int | sí |
| `stint_number` | int | 0.0 | int | sí |
| `tyre_age_at_start` | int | 0.0 | — | — |
<!-- fin:stints -->

### pit
DQ-01, DQ-02. Propuestas, todas como advertencia: **DQ-09** para cada fila de `pit`, la vuelta `lap_number + 1` del mismo (sesión, piloto) existe y tiene `is_pit_out_lap`; **DQ-10** sesión con vueltas de salida y sin filas en `pit` (se informa que la sesión no sirve para P1 desde este endpoint); **DQ-11** `lane_duration` mayor a 60 s; **DQ-13** vuelta de salida sin fila en `pit` en la vuelta anterior (detecta cobertura parcial).

<!-- campos:pit -->
| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `date` | str | 0.0 | — | — |
| `driver_number` | int | 0.0 | int | sí |
| `lane_duration` | float | 0.0 | — | — |
| `lap_number` | int | 0.0 | int | sí |
| `meeting_key` | int | 0.0 | — | — |
| `pit_duration` | float | 0.0 | double | sí |
| `session_key` | int | 0.0 | int | sí |
| `stop_duration` | float | 65.84 | — | — |
<!-- fin:pit -->

### race_control
DQ-01 y DQ-02 sobre `session_key, date, message`. La clave sin `message` se repite. **DQ-12** (propuesta): período de auto de seguridad o virtual sin mensaje de cierre (advertencia).

<!-- campos:race_control -->
| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `category` | str | 0.0 | — | — |
| `date` | str | 0.0 | — | — |
| `driver_number` | int | 75.66 | — | — |
| `flag` | str | 46.24 | — | — |
| `lap_number` | int | 0.0 | — | — |
| `meeting_key` | int | 0.0 | — | — |
| `message` | str | 0.0 | — | — |
| `qualifying_phase` | sólo nulos | 100.0 | — | — |
| `scope` | str | 46.24 | — | — |
| `sector` | int | 75.56 | — | — |
| `session_key` | int | 0.0 | — | — |
<!-- fin:race_control -->

### weather
DQ-01, DQ-02. `rainfall` toma 0 o 1.

<!-- campos:weather -->
| Campo | Tipos JSON | % nulos | Tipo SPEC-003 | Coincide |
| --- | --- | --- | --- | --- |
| `air_temperature` | float | 0.0 | — | — |
| `date` | str | 0.0 | — | — |
| `humidity` | float | 0.0 | — | — |
| `meeting_key` | int | 0.0 | — | — |
| `pressure` | float | 0.0 | — | — |
| `rainfall` | int | 0.0 | — | — |
| `session_key` | int | 0.0 | — | — |
| `track_temperature` | float | 0.0 | — | — |
| `wind_direction` | int | 0.0 | — | — |
| `wind_speed` | float | 0.0 | — | — |
<!-- fin:weather -->

Las reglas propuestas no están implementadas como expectativas ni tienen todas función y test: corresponde a S4.

## 4. Supuestos

| Origen | [SUPUESTO] | Resultado | Evidencia |
|---|---|---|---|
| SPEC-001 §4.3 | 24 h alcanzan para que una sesión se estabilice | **No determinado.** El snapshot disponible se tomó unas 43 h después de la carrera ([fechas](../evidence/s1/t1_sesiones.md)), así que no sirve para este supuesto (pendiente en la sección 7) | [T7](../evidence/s1/t7_snapshot_11428_20261201T130124Z.json) |
| SPEC-001 §8 | Límite para históricos sin autenticación | **Citado, no declarado en la documentación leída y no verificado empíricamente:** 3/s y 30/min; fuente a confirmar | [openf1.org/docs](https://openf1.org/docs/), [T3](../evidence/s1/t3_extraccion.md) |
| SPEC-001 §8 | Una solicitud por (sesión, endpoint) trae todo | **Sin indicios de paginación en `laps`** en la muestra (hasta 1344 filas; diferencias contra el resultado oficial en H11). **No determinado** para los demás endpoints | [T5 d](../evidence/s1/t5_pruebas.md) |
| SPEC-003 introducción, §3 y §9 | Nombres y tipos de campos | **Confirmado en la muestra**, con una salvedad: `pit_duration` está obsoleto según la documentación (H6) | [T4](../evidence/s1/t4_perfil.md) |
| SPEC-003 §4 | Corrección por combustible (definir en ADR) | **No determinado:** es una decisión de S5 | — |
| SPEC-003 §7 | Volumen de decenas de MB | **Parcial.** Entrada confirmada en orden de magnitud: 42 MB crudos y 3,13 MB en JSONL gzip estimados para 2023–2025 (medido con Python 3.11; con 3.14 salía 3,15 MB: el compresor cambia entre versiones). El tamaño de Gold, al que se refiere la sección, no se midió | [T6](../evidence/s1/t6_volumetria.md) |
| SPEC-001 §2 (no marcado como supuesto) | Free Edition impide llamar a OpenF1 desde Databricks | **Acceso saliente a OpenF1 desde serverless: verificado**, con este alcance: una solicitud, un workspace, un momento; no prueba estabilidad ni respuestas grandes (H13) | [Captura](../evidence/s1/egress_test_serverless_openf1_2026-12-01.png) |

## 5. Hallazgos que cambian las SPEC

| # | Sección afectada | Valor anterior | Valor medido | Propuesta |
|---|---|---|---|---|
| H1 | SPEC-001 §5, CA-04 | Endpoint sin datos: archivo vacío y `SUCCEEDED` | El vacío llega como 404. En 2023 Melbourne `pit` no trae filas y `laps` tiene 65 vueltas de salida ([T5 b](../evidence/s1/t5_pruebas.md)) | En `meetings`, `pit`, `race_control` y `weather`: estado `EMPTY`, sin archivo, que se vuelve a pedir en las corridas siguientes hasta un máximo (propuesta de SPEC-001 v0.2, sin medir: 3 corridas o 7 días desde el fin de la sesión) y se informa. En `sessions`, `drivers`, `laps` y `stints`: `FAILED` |
| H2 | SPEC-001 §3, §4.4 y §4.5 | Cada endpoint se consulta con `session_key` y no se repite si está `SUCCEEDED` | `meetings?session_key=9472` responde 404; por `meeting_key` responde 200 | `meetings` y `sessions` por `year`, en una partición sin `session_key`. Se vuelven a extraer cuando el descubrimiento encuentra sesiones nuevas o cambia el hash; si no, DQ-06 mandaría a cuarentena las vueltas de carreras nuevas |
| H3 | SPEC-001 §4.3, SPEC-000 §3 | Carreras = `session_type = Race`, terminadas hace 24 h o más | Incluye 6 sprints por temporada; hay carreras canceladas y futuras | `session_name = Race` y no cancelada; conservar el margen de 24 h desde `date_end` |
| H4 | SPEC-000 §3, brief | Alcance 2023–2025 | 2023–2025: 70 carreras. Con 2026: 92 | Decidir si 2026 entra en el MVP; dejar las temporadas como parámetro |
| H5 | SPEC-001 §4.5 | "Intervalo mínimo" sin valor | Límite citado de 30 por minuto (fuente a confirmar); sin cabeceras de límite | Fijar 2,5 s, secuencial |
| H6 | SPEC-003 §3 y §5 | `pit_duration` | Igual a `lane_duration` en 404 de 404 filas; la documentación anuncia su retiro al final de 2026. `stop_duration` nulo en 65,84 % | Usar `lane_duration`; `stop_duration` como opcional |
| H7 | SPEC-003 §4 `fct_pit_loss` | Vuelta de entrada y salida sin definir | Salida en `lap_number + 1` en 395 de 404 paradas. Las 9 excepciones son de 2026 Melbourne, que además tiene 15 vueltas de salida sin parada en la vuelta anterior | Salida = vuelta siguiente **sólo si** tiene `is_pit_out_lap`; excluir y contar el resto. Entrada = `lap_number` es una **inferencia** (no se contrastó `pit.date` con la ventana de la vuelta). Definir en S5 las paradas consecutivas, bajo roja o sin duración |
| H8 | SPEC-003 §4 `fct_pit_loss` | Depende de `pit` | 1 carrera de 9 sin datos de `pit` (H1) | Informar cobertura por carrera; evaluar reconstrucción desde `stints` y `laps` |
| H9 | SPEC-003 §4 | Sin regla para pasos largos | `lane_duration` hasta 2483,3 s y 37 pasos de más de 60 s: 34 en carreras con bandera roja (17 y 17) y 3 en carreras sin ella (74,7, 93,2 y 79,0 s) | Excluir por intervalo de bandera roja (definido en H10) y, aparte, marcar los mayores a 60 s |
| H10 | SPEC-003 §9 (pregunta) | Cómo identificar auto de seguridad y virtual | `category = SafetyCar`, `flag` nulo; conviven `VIRTUAL SAFETY CAR …` y `VSC …`, además de `SAFETY CAR THROUGH THE PIT LANE`. Despliegues y cierres no coinciden: 13 y 10 (auto), 10 y 8 (virtual); en Shanghai un virtual pasa a auto de seguridad sin mensaje de cierre. `lap_number` nunca nulo en los 1023 mensajes de la muestra de S1; sobre 2024 y 2025 completos hay 1 nulo en 4390 mensajes de carrera (Miami 2024, categoría `Other`, `PINK HEAD PADDING MATERIAL MUST BE USED`, no es un mensaje de auto de seguridad: [medición](../evidence/s5/paso0.md)) | Para S5, a validar con tests: clasificar por `message`; un auto de seguridad cierra un virtual abierto; roja desde `RED` o `SESSION ABORTED` hasta `SESSION STARTED` ([secuencias](../evidence/s1/t5_pruebas.md)), incluyendo el relanzamiento (sus mensajes no son `category = SafetyCar`); tras `IN THIS LAP`, excluir por piloto hasta completar la vuelta de relanzamiento; bandera a cuadros como último cierre; asignar vueltas por fecha (inferencia: `lap_number` del mensaje no es por piloto) |
| H11 | SPEC-003 §3 `laps` | Granularidad: "una vuelta de un piloto en una sesión" | 50 pilotos-sesión difieren de `session_result.number_of_laps`; en los 42 con una fila de más, la última no tiene `lap_duration`. En 2026 Lusail, 8 pilotos no tienen la vuelta 22. Un piloto-sesión de 2024 Interlagos no tiene dato oficial y quedó fuera de la comparación | Precisar la granularidad como "vuelta registrada", que puede no estar completada; agregar DQ-07 (no detecta faltantes al final) y DQ-08 |
| H12 | SPEC-003 §3 `weather` | `rainfall` sin tipo | Entero 0 o 1 | Tipar como booleano en Silver |
| H13 | SPEC-001 §2, SPEC-000 §6, brief, CLAUDE.md | La extracción corre fuera de Databricks porque Free Edition restringe el acceso saliente | Una solicitud desde serverless respondió 200 | Mantener GitHub Actions por la cuota diaria de serverless (consumo no medido) y por no depender de una lista de dominios no publicada, además de separar extracción y transformación (incorporado a SPEC-001 §2 v0.2); repetir la prueba antes de depender de la otra vía |
| H14 | SPEC-003 §6 DQ-02 | Deduplicar quedándose con el registro más reciente | No se midió: si un par se extrae otra vez, una fila que la fuente haya eliminado sobreviviría a la deduplicación | Toda extracción escribe un archivo nuevo y Silver toma la última de cada (sesión, endpoint), con desempate determinista |

## 6. Reproducibilidad
Dos descargas de los seis endpoints de `session_key=9472`, con unos 3 minutos de diferencia: sha256 del cuerpo crudo y del contenido canónico iguales en los seis ([T5 e](../evidence/s1/t5_pruebas.md)). No dice nada sobre cambios a horas o días.

## 7. Pendientes
- Supuesto de 24 h: tomar un snapshot de la carrera del 06/12/2026 (`session_key=11436`) apenas salga de la ventana en vivo y otro 24 h después ([cómo correrlo](../exploration/README.md)).
- Snapshot de comparación de `session_key=11428`, que mide estabilidad a más de 43 h.
- Cuántas carreras fuera de la muestra carecen de `pit`.
- Causa del desalineamiento de `pit` en 2026 Melbourne y de la vuelta 22 faltante en 2026 Lusail.
- Cuántos pasos de más de 60 s caen dentro de un intervalo de bandera roja.
- Respuesta de la API durante una ventana en vivo y cabeceras de un 429 (no se provocó).
- Estabilidad del acceso saliente desde serverless y su comportamiento con respuestas grandes.
- Duración real del backfill: la de [T6](../evidence/s1/t6_volumetria.md) es calculada.
- Tolerancia de cuarentena por corrida (se define en S4).
- Fuente del límite de tasa (3 por segundo y 30 por minuto): hoy está citado y la documentación leída no lo declara.
- Decidir fixtures reales o sintéticas ([ADR-003](decisions/ADR-003-fixtures-y-licencia-de-datos.md)), antes de mergear a `main`, y elegir la licencia del código (independiente; todavía no hay archivo `LICENSE`).
- Aclarar con OpenF1 si su licencia alcanza a los datos de la API (no se consultó).
- Unificar la numeración de reglas DQ entre este contrato y SPEC-003 v0.2 (ver sección 3).
- Confirmar si la temporada 2026 entra en el MVP (H4; SPEC-000 la deja pendiente).

## 8. Historial
| Versión | Fecha | Cambio |
|---|---|---|
| 0.0 | 29/11/2026 | Plantilla |
| 0.1 | 01/12/2026 | Mediciones sobre la muestra de S1 |
| 0.2 | 04/12/2026 | Alineado con las SPEC v0.2: el límite de tasa pasa de documentado a citado (la documentación leída no lo declara); sección de licencia y uso de los datos con el `LICENSE` de OpenF1 leído; H13 y H1 alineados con SPEC-001 v0.2; aviso sobre la numeración de DQ-07 en adelante frente a SPEC-003 v0.2; pendientes ampliados |

Datos de [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0.
