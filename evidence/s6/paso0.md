# S6 · Paso 0: relevamiento antes de orquestar

Relevado el 26/12/2026, sólo lectura: no se desplegó, no se corrió nada en el workspace ni se creó
ningún recurso. Rama `s6-orquestacion` desde `main` (`ba8f03f`, con S4 y S5 mergeados).

Cada afirmación lleva su origen: **docs** (documentación oficial leída), **workspace** (consulta de
sólo lectura con el perfil `pitwall`), **repo** (código del repositorio) o **sin verificar**.

> **Este documento es el relevamiento previo, con propuestas; no describe lo implementado.** Lo que
> cambió al construir (verificado contra el código y los workflows al cierre de S6):
> - `deploy.yml`: el job de los PR se llama `plan` (hace `validate` y `plan`, y falla si el plan
>   borra o recrea algo, no sólo `validate`) y el *environment* es `databricks-deploy`, no `deploy`.
>   Su `concurrency` (`deploy-bundle`) no se comparte con la de `ingest.yml` (`ingest`), como en §3.
> - `ingest.yml`: el extractor escribe `session_files` en `$GITHUB_OUTPUT` (no `new_files`) y no
>   cuenta los catálogos; el cron es `7 12 * * 2`.
> - Reporte de calidad: la re-extracción vacía con filas viejas en Silver es **advertencia**, no
>   error (§7). Las métricas DQ-03, DQ-04, DQ-05 y DQ-07 se calculan con SQL sobre Silver, no
>   leyendo el `event_log` desde el notebook.
> - SPEC-002 §8 (`FAILED` permanente): se decidió la distinción recomendada, pero la sesión no se
>   marca como no procesable; la spec ya está corregida (la última frase de §9 quedó cumplida).
>
> Los resultados de las pruebas están en `prueba_a.md` a `prueba_g.md`.

## 1. Estado actual del bundle y de `pitwall_job` (repo y workspace)

- `databricks.yml`: bundle `pitwall-lakehouse`, un solo target `dev` (por defecto, sin
  `mode: development`), `include: resources/*.yml`, `sync` de `pipelines` y `src` únicamente. El host
  no está en el archivo.
- `resources/`: `pitwall_job.yml` (el job), `silver.yml` (pipeline serverless `pitwall_silver`,
  `continuous: false`, `numUpdateRetryAttempts: 0`) y `bronze.yml` (volumen `autoloader_state`,
  `prevent_destroy`).
- `pitwall_job` (desplegado; el workspace lo muestra con `edit_mode: UI_LOCKED`, es del bundle):

| Tarea | Tipo | Depende de | Reintentos | Timeout |
|---|---|---|---|---|
| `bronze` | notebook, serverless | — | 2 | 1800 s |
| `silver` | pipeline (`full_refresh: false`) | `bronze` | 1 | 1800 s |

  Con `disable_auto_optimization: true` en ambas, para que serverless no sume reintentos propios.
- Notificaciones: `email_notifications.on_failure` a nivel del job, con
  `${workspace.current_user.userName}` (se resuelve al desplegar; el correo no está en el repo). El
  workspace confirma una dirección en `on_failure`. Sin notificaciones por tarea.
- `max_concurrent_runs: 1` con `queue.enabled`. **Sin** `schedule`, **sin** `trigger`, sin
  parámetros del job, sin timeout del job.
- **No tiene** tarea de Gold ni de reporte de calidad. Gold sólo se corrió a mano
  (`exploration/s5_run_gold.py`).
- Warehouse (workspace): uno, "Serverless Starter Warehouse", `PRO`, serverless, `2X-Small`,
  autoparada a los 10 min, hoy detenido.

## 2. Gold dentro del job

**Docs.** La tarea SQL pide un warehouse serverless o pro; la fuente `file` admite varias sentencias
separadas por `;`, pero **un solo archivo por tarea** (workspace o Git). La página de límites de Free
Edition no nombra las tareas SQL ni como soportadas ni como excluidas; lo único que da es "un SQL
warehouse, `2X-Small`". Cómo se comporta el archivo cuando falla una sentencia no está documentado.
Fuentes: <https://docs.databricks.com/aws/en/jobs/sql>,
<https://docs.databricks.com/aws/en/getting-started/free-edition-limitations>.

**Por qué una tarea SQL por archivo no sirve para el requisito.** Con un archivo por tarea, cada tabla
nueva exige una tarea nueva en `resources/`: es "tocar el job". Un `for each` sobre los archivos
tampoco: la documentación no dice que la ruta del archivo SQL acepte el valor del lazo (`{{input}}`
se documenta para los parámetros). Además el `warehouse_id` es del workspace y habría que guardarlo en
el repo o resolverlo por variable (la búsqueda por nombre no figura en lo que leí).

**Propuesta: una tarea `gold` de tipo notebook, serverless, igual que `bronze`.**
`pipelines/gold_run.py` recibe la carpeta `sql/gold` y ejecuta cada archivo con `spark.sql`, en orden
de nombre, usando `pitwall.gold.statement` (ya existe y es la que usó S5). Una tabla nueva es un
archivo nuevo en `sql/gold/` y una línea en `gold.TABLES` (el registro de claves); el job no cambia.
Cambios que implica: agregar `sql` al `sync` del bundle.

Salvaguardas que se testean (hoy no existen):
1. Un test que falla si hay un `.sql` en `sql/gold/` que no está en `TABLES`, o al revés.
2. Un test estático de dependencias: el archivo N sólo lee tablas `pitwall.gold.*` creadas por
   archivos menores que N. Protege el orden numérico, que es la única garantía de dependencias.
3. Gold no se ejecuta si Silver falló (`depends_on: silver`, valor por defecto `ALL_SUCCESS`).
4. Criterio de aceptación: la primera corrida de Gold en el job debe dar las mismas filas y el mismo
   hash por tabla que S5 (`evidence/s5/verificacion.json`), porque el SQL se validó en el warehouse y
   en Spark local, no en serverless de jobs.

Alternativa descartada: ocho tareas SQL contra el warehouse (cada tabla nueva toca el job, y el
`warehouse_id` va al repo). Costo de la propuesta: Gold gasta cuota de cómputo serverless de jobs y no
del warehouse; el tiempo de Gold en el job **no está medido**.

Recálculo no atómico entre tablas (documentado en `gold.py`): si una sentencia falla a mitad, las
anteriores ya quedaron reemplazadas. Se informa, no se resuelve en S6.

## 3. Cómo dispara `ingest.yml` al job

**Propuesta A:** el workflow, tras extraer, corre `databricks bundle run pitwall_job`.
**Propuesta B:** un trigger de llegada de archivos en el volumen.

- B en la documentación: existe, requiere Unity Catalog y admite volúmenes, revisa "cada minuto, con el
  mejor esfuerzo". Sin límite de archivos si el volumen tiene eventos de archivo habilitados; sin eso,
  hasta 10.000 archivos (hoy hay 292). **Free Edition: no se menciona ni a favor ni en contra** y no se
  puede probar sin desplegar un job con el trigger. Fuente:
  <https://docs.databricks.com/aws/en/jobs/file-arrival-triggers>.
- **Elección: A.** El extractor sube archivos durante varios minutos y recién al final actualiza el
  manifiesto y decide si hubo fallas: sólo el workflow sabe cuándo la entrega está completa y si
  corresponde disparar (SPEC-002 §3), y con A el resultado del job queda en la misma corrida de
  Actions que el correo.

Cambios en `ingest.yml` para A (todo sin implementar):
- Instalar la CLI con `databricks/setup-cli` fijada por SHA, como las demás acciones.
- Saber si hubo archivos nuevos: hoy el extractor sólo imprime un resumen en el log. Propuesta:
  que `ingestion/run.py` escriba `new_files=N` en `$GITHUB_OUTPUT` (cuenta líneas `SUCCEEDED` con
  archivo; función pura, testeable con mocks; es también el test de CA-06).
- Paso condicional: `bundle run pitwall_job` si `new_files > 0` o `force`, y la entrada
  `run_databricks` no es falsa. El extractor ya sale con código 1 si hay `FAILED`, lo que corta
  el workflow antes del `run`.
- `concurrency` común con el despliegue (grupo único de Databricks, sin cancelar).
- **Sin verificar:** la documentación que leí de `bundle run` no dice si espera a que termine, ni qué
  código de salida devuelve si el job falla, ni qué pasa con la corrida del job si Actions mata el
  proceso. Se verifica con la falla inducida (§8); sin eso, el diseño no se da por probado.

## 4. Autenticación desde Actions

**Estado (workspace):** hay un token personal, `github-actions-pitwall`, creado el 07/12/2026, que
**vence el 06/01/2027** (30 días). El workspace no tiene ningún principal de servicio (lista vacía).

**Docs:**
- Federación OIDC de GitHub y OAuth M2M requieren un principal de servicio. La federación se crea con
  `databricks account service-principal-federation-policy create`, un comando de **cuenta**.
  Free Edition dice "No access to the account console or account-level APIs". Es una inferencia
  (la documentación no lo dice con esas palabras), pero con ella OIDC queda **muy improbable**.
- Los administradores del workspace pueden agregar principales de servicio desde la configuración del
  workspace, sin consola de cuenta, y crear su secreto OAuth. Free Edition no menciona principales de
  servicio ni OAuth. **Sin verificar** si Free Edition lo permite: probarlo implica crear un principal
  de servicio, o sea un cambio en el workspace que no hago sin tu confirmación.
- Secretos OAuth: hasta 1 año de vida; sin lifetime, 14 días. Tokens de acceso de 1 hora. Databricks
  "no envía avisos de vencimiento". Los tokens personales: vencen a lo más al año, sin lifetime a
  los 14 días, y los que pasan 90 días sin usarse se revocan. Ninguna de las dos formas se renueva:
  se crea otra.
- Fuentes: <https://docs.databricks.com/aws/en/dev-tools/auth/provider-github>,
  <https://docs.databricks.com/aws/en/dev-tools/auth/oauth-m2m>,
  <https://docs.databricks.com/aws/en/dev-tools/auth/pat>.

**Por qué cambiar de principal no es gratis.** El estado del bundle vive en
`/Workspace/Users/<usuario>/.bundle/pitwall-lakehouse/dev`, y las notificaciones usan
`${workspace.current_user.userName}`. Desplegar como otro principal crearía un segundo job y otra
carpeta, y el correo iría al identificador del principal, no a tu casilla. Habría que fijar
`workspace.root_path`, pasar el correo como variable y migrar. Es un costo real a pagar sólo si el
principal de servicio existe.

**Propuesta:** seguir con tu token personal, **nuevo, de 90 días**, cargado por vos como secreto
(`DATABRICKS_TOKEN` y `DATABRICKS_HOST`; no los pido ni los escribo). Y un control del vencimiento:
un paso del workflow semanal lista los tokens con el mismo token (`databricks tokens list`), y si al
actual le quedan menos de 14 días hace fallar la corrida con un mensaje claro, que dispara el correo
de Actions. El vencimiento deja de ser una sorpresa. Si querés probar el principal de servicio, es
un experimento aparte, con tu confirmación antes de crearlo.

## 5. Despliegue desde CI

**Docs:** la acción oficial es `databricks/setup-cli`; el despliegue ya valida el bundle, y la página
también muestra un `validate` explícito. Fuente: <https://docs.databricks.com/aws/en/dev-tools/ci-cd/github>.
**GitHub:** el repo es público, así que los *environments* con revisores requeridos están disponibles
en el plan Free (hasta 6 revisores; basta uno). Fuente:
<https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments>.

Propuesta, un workflow nuevo `deploy.yml`:
- `pull_request` → job `validate`: `databricks bundle validate`. Necesita autenticación (resuelve el
  usuario actual), así que usa los secretos del repositorio; GitHub no los pasa a los forks.
- `push` a `main` → job `deploy`, con `environment: deploy`, revisor requerido: vos, restringido a la
  rama `main`, y **sin** "Prevent self-review" (sos la única persona; con esa opción nadie podría
  aprobar). Hace `validate` + `bundle deploy`.
- Sin target `prod`: hay un workspace y una persona; el *environment* se llama `deploy` para no
  confundirlo con un target.
- No encadena con el CI (`ci.yml` es otro workflow): la aprobación manual es el punto donde mirás que
  el CI de `main` esté en verde, como hice con los merges. Alternativa más compleja (`workflow_run`),
  descartada.
- **Límite que conviene decir:** los secretos del repositorio los puede leer cualquier workflow del
  repo, no sólo el de despliegue; la aprobación protege que el *deploy* corra, no el token. Con un único
  escritor y forks sin secretos es aceptable. Aislarlo de verdad exigiría el token sólo en el
  *environment*, y entonces la ingesta del martes también esperaría tu aprobación.
- Nada de `databricks bundle deploy` o `run` mío, local, sin tu confirmación (regla de CLAUDE.md).

## 6. Cron del martes 12:00 UTC

**Docs (GitHub):** el cron corre en UTC y **sólo en la rama por defecto**, con el último commit; el
intervalo mínimo es 5 minutos; puede demorarse con mucha carga y, con carga suficiente, **descartar**
corridas en cola; **en un repo público se desactiva solo si pasan 60 días sin actividad**. La página no
define "actividad" ni dice si se avisa al dueño. Fuentes:
<https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule>,
<https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows>.

**Sin verificar** (no pude leer la página oficial de notificaciones): a quién le llega el correo de
una corrida programada que falla. Lo que se cuenta en foros es que va a quien editó por última vez
la línea `cron`; no lo doy por hecho.

Consecuencias para el diseño:
- Un martes con la corrida descartada o demorada no es un error del proyecto. El margen de 24 h del
  filtro de `plan.py` alcanza: una carrera de domingo termina ~15:00-16:00 UTC y el martes 12:00 está a
  unas 44 h.
- La desactivación a los 60 días es el riesgo real **después** de cerrar el proyecto. No agrego
  commits automáticos de "mantener vivo" (ruido y permiso de escritura). Se documenta y se revisa la
  pestaña Actions de vez en cuando.
- El cron `0 12 * * 2` cae justo en la hora en punto; lo habitual es usar un minuto raro (por ejemplo
  `7 12 * * 2`) para evitar el pico. Es una precaución de fuentes secundarias, no de la documentación
  oficial; a vos te toca decidir.
- Una corrida programada no tiene `inputs`: `seasons` sale del año en curso, `dry_run` queda falso y
  `force` falso.

## 7. Reporte de calidad

**Dónde vive:** tarea `quality` del job, después de `gold` (SPEC-002 §4), notebook serverless
`pipelines/quality_report.py` que sólo conecta; la lógica es `src/pitwall/quality.py` (funciones
puras que reciben conteos y devuelven controles con su severidad) y reutiliza lo ya testeado:
`pitwall.verification` (Bronze contra manifiesto), la identidad de `exploration/s4_verify.py`
(que pasa a `src`, porque `exploration` no es código de producción) y las claves de `gold.TABLES`.
Resultado: una tabla Delta `pitwall.quality.run_report`, una fila por control y por corrida
(`run_id`, `check`, `layer`, `severity`, `observed`, `expected`, `status`), en un esquema nuevo
creado por el bundle; más un resumen impreso en la salida de la tarea. Acumula historial (CA-02 de
SPEC-003 pide las métricas "de cada corrida").

| Control | Severidad si falla |
|---|---|
| Conteos Bronze, Silver, cuarentena y Gold por tabla | informativo |
| Bronze = filas del manifiesto, por archivo (última línea `SUCCEEDED` por ruta) | **error** |
| Archivos de Bronze (`_source_file`) sin línea `SUCCEEDED` en el manifiesto | **error** |
| Bronze = reemplazada + Silver + cuarentena + descartes (identidad de S4) | **error** |
| Claves repetidas o nulas en Silver y en Gold (`gold.TABLES`) | **error** |
| Filas con `_rescued_data` no nulo | advertencia si > 0; **error** si pasa de 1 % de las filas del endpoint |
| Cuarentena sobre el 1 % | ya lo corta el pipeline (`expect_or_fail`); el reporte sólo la muestra |
| Métricas de expectativas de la última actualización (`event_log`): DQ-03, DQ-04, DQ-05, DQ-07 | advertencia (se informa el conteo; no frena) |
| **Re-extracción vacía:** clave cuya última línea del manifiesto es `SUCCEEDED` con 0 filas y que tiene filas en Silver | **error** (Silver quedaría con datos viejos sin avisar; límite de SPEC-003 §7) |
| Pares con última línea `FAILED`, o `EMPTY` dentro del plazo | advertencia (SPEC-002 §3) |
| Una tabla de Gold con menos filas que en la corrida anterior | advertencia |

Dos cosas a tener en cuenta:
- El error **no se lanza hasta haber escrito la tabla**: el reporte queda aunque la tarea falle, y
  la falla dispara el correo del job.
- Los umbrales (1 % de `_rescued_data`; caída de Gold) son de partida, no medidos: se marcan
  `supuesto` en el código, como los de S5.

Sobre `event_log`: `s4_verify.py` lo leyó desde el warehouse con éxito en S4 (evidencia en
`evidence/s4`); desde un notebook serverless **no está probado**.

## 8. Falla inducida, reversible

Un parámetro del job, `inject_failure`, vacío por defecto. Si vale `gold`, la tarea ejecuta **antes** de
las sentencias de Gold una consulta a una tabla que no existe: falla con un error real de Spark
(`TABLE_OR_VIEW_NOT_FOUND`), sin tocar ninguna tabla de Gold, y SPEC-002 CA-03 pide justo eso (SQL
inválido, con la tarea y el error en el correo).
- Se dispara con `databricks bundle run pitwall_job --params inject_failure=gold` (desde el workflow
  con una entrada `inject_failure`, o a mano). No hay nada que revertir: el siguiente `run` sin el
  parámetro corre normal y la prueba no deja cambios en el repo ni en el workspace.
- Prueba: la corrida del job en `FAILED` con la tarea y el error, el correo recibido (captura tuya, o
  yo lo busco en tu Gmail con el conector, sólo lectura, si me lo autorizás), y la corrida de Actions
  en rojo, con el código de salida de `bundle run` visto por primera vez.
- Opcional, para CA-04 (si falla una tarea previa, las siguientes no corren): una segunda falla con
  `inject_failure=bronze`, que muestra a `silver` y `gold` en "upstream failed" tras los 3 intentos
  de `bronze`.
- Costo: un parámetro de prueba en el código de producción, documentado. Alternativa descartada:
  editar un archivo SQL a propósito y revertir el commit, que contamina el historial.
- Nota: la notificación del job no se envía por cada reintento, sólo al agotarse
  ([docs](https://docs.databricks.com/aws/en/jobs/notifications)); Gold no tiene reintentos.

## 9. Lo que no voy a hacer

- No desplegar ni correr nada del bundle ni crear nada en el workspace (principal de servicio,
  token, trigger) sin tu confirmación explícita; tampoco pedir ni escribir secretos.
- No usar el trigger de llegada de archivos: no se puede probar en Free Edition sin desplegarlo, y
  no sabe cuándo terminó la extracción.
- No migrar a OIDC ni a un principal de servicio: depende de una consola de cuenta que Free Edition
  no tiene; sólo si lo pedís, como experimento aparte.
- No agregar un target `prod`, ni commits automáticos para mantener vivo el cron, ni un ADR (las
  decisiones de acá se revierten con un archivo).
- No resolver la pregunta de SPEC-002 §8 sobre el `FAILED` permanente sin que la decidas (abajo).
- No cargar 2023 ni ampliar el alcance de S7 en adelante.
- No corregir SPEC-002 hasta que el código la contradiga.

## Decisiones que necesito de vos

1. **A** (disparo desde Actions), recomendada.
2. **Gold como notebook** que recorre `sql/gold/`, recomendada.
3. **Token personal nuevo de 90 días + control de vencimiento**, recomendada; el principal de
   servicio sólo como experimento aparte.
4. **`FAILED` permanente** (SPEC-002 §8): recomiendo la distinción que ya propone la spec (el agotado
   por plazo se informa como advertencia y no bloquea el Job; el transitorio sí bloquea).
5. Minuto del cron: `7 12 * * 2` o `0 12 * * 2`.
6. Prueba de punta a punta con la temporada 2026 (datos nuevos, unas 150 solicitudes y 7 minutos de
   extracción), antes relevando sus tipos contra 2024 y 2025 como se hizo en S3. Riesgo: un campo nuevo.
7. Falla inducida sólo en `gold`, o también en `bronze`.
