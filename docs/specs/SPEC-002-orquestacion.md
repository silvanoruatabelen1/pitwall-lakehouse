# SPEC-002: Orquestación

**Versión:** 0.2 · **Estado:** borrador · **Relacionada con:** SPEC-000 (RF-11, RF-12, RNF-06), SPEC-001, SPEC-003

## 1. Propósito
Coordinar extracción, carga Bronze, pipeline Silver y construcción de Gold, con reintentos, manejo de fallas y notificaciones.

## 2. Alcance
**Hace:** disparo programado y manual, secuencia de tareas, reintentos, notificaciones, reproceso parametrizado.
**No hace:** lógica de extracción o transformación (SPEC-001 y SPEC-003).

## 3. Disparo y parámetros
- **Programado:** workflow de GitHub Actions semanal, martes 12:07 UTC (una carrera de domingo queda a unas 45 h de su fin; ver el margen de 24 h en la sección 8; el minuto 7 evita la hora en punto, de carga alta en GitHub). Pide `--current-seasons`: el año en curso y, en enero, también el anterior. GitHub corre las programadas sólo desde la rama por defecto, puede demorarlas o descartarlas con carga alta y, en un repositorio público, las desactiva a los 60 días sin actividad.
- **Manual:** `workflow_dispatch` con inputs `seasons` (vacío: el año en curso; su `default` es vacío porque con `"2024"` las corridas manuales usaron 2024 aunque se pidió el campo vacío), `session_keys`, `endpoints`, `dry_run`, `force` y `run_databricks`.
- El workflow ejecuta `databricks bundle run pitwall_job` si no es `dry_run` y la extracción terminó sin pares `FAILED` transitorios y subió al menos un archivo de **sesión** nuevo (los catálogos `sessions` y `meetings` no cuentan). Un `force` que reextrae una sesión sube archivos nuevos y por eso también lo dispara. `run_databricks` lo fuerza aunque la extracción haya fallado o no haya archivos nuevos, para reintentar cuando el job falló la semana anterior.
- Un par en estado `EMPTY` (404 de SPEC-001) dentro de su plazo de reintento no es una falla: no hace terminar la corrida con error ni impide disparar el Job. Aparece en el resumen del log como pendiente.

## 4. Flujo
```mermaid
sequenceDiagram
  autonumber
  participant GH as GitHub Actions
  participant API as OpenF1
  participant V as UC Volume
  participant J as Lakeflow Job
  participant B as Bronze (Auto Loader)
  participant P as Silver (Lakeflow pipeline)
  participant G as Gold (SQL)
  GH->>V: Lee manifiesto
  loop Pares pendientes (con backoff)
    GH->>API: GET endpoint
    API-->>GH: JSON
    GH->>V: Sube JSON.gz
  end
  GH->>V: Actualiza manifiesto
  alt Sin archivos nuevos y sin force
    GH-->>GH: Termina con éxito (sin trabajo)
  else Hay archivos nuevos
    GH->>J: bundle run pitwall_job
    J->>B: Tarea bronze (Auto Loader, availableNow)
    J->>P: Tarea silver (actualización de pipeline)
    J->>G: Tarea gold (consultas SQL)
    J->>G: Tarea reporte de calidad
  end
  J--)GH: Estado final
  Note over GH,J: Ante falla del Job: correo del Job (probado en la prueba B de S6). El correo de GitHub Actions ante una falla del workflow es el aviso estándar de GitHub y no se probó
```

## 5. Política de reintentos y fallas
| Paso | Error | Reintento | Si se agota |
|---|---|---|---|
| Extracción (por par) | 429 / 5xx / timeout | Backoff interno (SPEC-001) | Par `FAILED`; la corrida termina con error y no dispara el Job |
| Extracción (por par) | 404 (`EMPTY`) | No se reintenta en la corrida; vuelve a pendiente en las corridas siguientes dentro del plazo de SPEC-001 | Dentro del plazo: no es falla y no bloquea el Job. Agotado el plazo en un endpoint obligatorio o en `sessions`: `FAILED` por plazo agotado, que no hace fallar la corrida ni bloquea el Job (sección 8) |
| Tarea bronze | Error transitorio | 2 reintentos | Falla el Job + correo |
| Tarea silver | Error de pipeline | 1 reintento | Falla el Job + correo; Gold no se ejecuta |
| Tarea gold | Error de SQL | Sin reintento (error lógico) | Falla + correo; el reporte de calidad no se ejecuta |
| Tarea quality | Algún control con severidad error | Sin reintento | Falla el Job + correo; el reporte se escribe antes de fallar |

Regla: Gold nunca se recalcula sobre una Silver que falló, para no publicar resultados incompletos como completos. Del mismo modo, el reporte de calidad sólo se ejecuta si Gold terminó bien. Las advertencias del reporte (por ejemplo, filas en cuarentena) no hacen fallar el Job.

## 6. Requerimientos no funcionales específicos
- Tareas encadenadas con dependencias explícitas; nunca más de 5 tareas concurrentes (límite de Free Edition).
- Una sola pipeline Lakeflow activa (límite de Free Edition).
- Timeout por tarea configurado; notificaciones de falla por correo en el Job.
- Todo definido en `resources/` del bundle; nada creado a mano en la interfaz.

## 7. Criterios de aceptación
- **CA-01:** una corrida programada sin carreras nuevas termina con éxito sin disparar el Job.
- **CA-02:** el backfill completo termina con éxito de punta a punta; captura del Job en `evidence/`.
- **CA-03:** una falla inducida (endpoint inexistente o SQL inválido) genera un correo que identifica el job y la tarea que falló. La causa concreta no viene en el correo: está en la salida del run. Con ese alcance se da por cumplido (prueba B de S6).
- **CA-04:** si Silver falla, Gold no se ejecuta.
- **CA-05:** reprocesar una sola sesión con `force` no modifica datos de otras sesiones.
- **CA-06:** una corrida con pares `EMPTY` dentro de su plazo y al menos un archivo nuevo termina con éxito y dispara el Job. Test con mocks del manifiesto. [Agregado en 0.2]

## 8. Supuestos y preguntas abiertas
- [SUPUESTO] Frecuencia semanal.
- [DECIDIDO] Efecto de un `FAILED` permanente: el `FAILED` transitorio (429, 5xx, timeout) bloquea el Job; el `FAILED` por plazo agotado (`sin resultados tras el plazo de reintento`) se informa como advertencia de Actions, la corrida termina con éxito y no bloquea al resto. **Límite conocido:** la sesión no se marca como no procesable. `is_pending` devuelve verdadero para todo par `FAILED`, así que un par con el plazo agotado se vuelve a pedir en cada corrida semanal (una solicitud de más por par, sin efecto sobre los datos).
- [MEDIDO] Estabilización de los datos de una carrera (Yas Marina, `session_key=11436`, fin 06/12/2026 15:00 UTC según `date_end`). Dos snapshots de `drivers`, `laps`, `stints`, `pit`, `race_control` y `weather`, a ~20 h (07/12 11:26 UTC) y a ~69 h (09/12 12:31 UTC): los seis endpoints dan las mismas filas, el mismo hash crudo y el mismo hash canónico (`evidence/s1/t7_*`). Alcance: una sola carrera y ninguna medición antes de las 20 h; no se sabe si se estabilizan antes, y 24 h es un margen elegido, no un mínimo medido.
- [DECIDIDO] Sólo se extraen sesiones con al menos 24 h desde su fin, y el cron corre el martes 12:07 UTC. El filtro de 24 h está en el extractor (SPEC-001 §4.3, `ingestion/plan.py`) y el cron está en `ingest.yml`.
- [VERIFICADO] `databricks bundle run pitwall_job` termina con código de salida 1 cuando el Job falla (pruebas B y C de S6), así que el paso de Actions falla y GitHub avisa.
- [NO VERIFICADO] Que GitHub dispare el cron: el primer horario (29/12/2026 12:07 UTC) no disparó en los primeros 53 minutos, con el workflow activo y el `cron` en la rama por defecto (`evidence/s6/prueba_g.md`). Cuatro corridas manuales reales desde `main`, sin archivos de sesión nuevos, terminaron en verde con `run-job` salteado y el control del token en verde, tres con 2024 y la última con `--current-seasons` (2026): lo que no se vio es el disparo programado en sí ni cómo evalúa `inputs.seasons` una corrida programada, que no tiene `inputs`.
- [PENDIENTE] Auto-scoping del token del CI (no implementado; decidir antes de fines de enero de 2027). Databricks reduce un token de más de 30 días a los scopes que usó durante una ventana de observación de 30 días que empieza con su primera llamada a la API: el token conserva acceso completo mientras tanto, la ventana no se puede extender, avisa por correo 7 días antes y se aplica una sola vez ([docs](https://docs.databricks.com/aws/en/dev-tools/auth/pat), actualizada el 23/12/2026). El token del CI (`github-actions-pitwall-ene2027`, creado el 27/12/2026, vence el 25/02/2027) está en `AUTOSCOPE_STATE_RUNNING` con los scopes inferidos `files`, `authentication`, `workspace`, `jobs`, `pipelines` y `unity-catalog`. La API no muestra cuándo empezó la ventana; su primera corrida de Actions fue el 27/12 a las 03:02 UTC, así que debería cerrar hacia el 26/01/2027 (estimación). Riesgo: lo que el CI no llame dentro de la ventana, por ejemplo un deploy que cambie un recurso, falla después con un error que nombra el scope que falta. Opciones: (a) dejar que se aplique solo; (b) fijar a mano los scopes inferidos antes del aviso, desde la interfaz (*Update token*) o con `PATCH /api/2.0/token/<id>` con `update_mask: scopes`; (c) pausar el auto-scoping en todo el workspace (el token quedaría con acceso completo; no se verificó que el ajuste exista en Free Edition); (d) tokens de 30 días o menos, que no entran en el auto-scoping, con rotación mensual. Sin decidir. No se verificó si la CLI de `databricks tokens create` acepta scopes, ni a qué scope corresponde cada operación de `bundle deploy`: la documentación no lo dice.
- [NO VERIFICADO] Qué pasa con la corrida de Databricks si el job de GitHub vence por tiempo (210 min) o se cancela a mano: no se probó si `bundle run` cancela el run remoto o lo deja corriendo.
- [PREGUNTA] ¿Conviene usar un disparador por llegada de archivos en el volumen en lugar de `bundle run` desde Actions? Evaluar disponibilidad en Free Edition.

## 9. Historial
| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 29/11/2026 | Borrador inicial (versión Databricks) |
| 0.2 | 04/12/2026 | Un 404 clasificado como `EMPTY` dentro de su plazo no cuenta como falla ni bloquea el Job (SPEC-001 v0.2); CA-06 agregado; se registran las preguntas sobre el `FAILED` permanente y sobre el margen de 24 h frente a la ejecución semanal |
