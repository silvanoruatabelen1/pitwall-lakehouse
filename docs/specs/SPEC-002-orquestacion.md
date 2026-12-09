# SPEC-002: Orquestación

**Versión:** 0.2 · **Estado:** borrador · **Relacionada con:** SPEC-000 (RF-11, RF-12, RNF-06), SPEC-001, SPEC-003

## 1. Propósito
Coordinar extracción, carga Bronze, pipeline Silver y construcción de Gold, con reintentos, manejo de fallas y notificaciones.

## 2. Alcance
**Hace:** disparo programado y manual, secuencia de tareas, reintentos, notificaciones, reproceso parametrizado.
**No hace:** lógica de extracción o transformación (SPEC-001 y SPEC-003).

## 3. Disparo y parámetros
- **Programado:** workflow de GitHub Actions semanal, martes 12:00 UTC (una carrera de domingo queda a unas 45 h de su fin; ver el margen de 24 h en la sección 8). Diseñado, sin implementar: `ingest.yml` sólo tiene `workflow_dispatch`.
- **Manual:** `workflow_dispatch` con inputs `seasons`, `endpoints`, `force`, `run_databricks`.
- Si la extracción terminó sin pares `FAILED` por falla transitoria y subió al menos un archivo nuevo (o `force`), el workflow ejecuta `databricks bundle run pitwall_job`.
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
  Note over GH,J: Ante falla: correo de GitHub Actions y notificación por correo del Job
```

## 5. Política de reintentos y fallas
| Paso | Error | Reintento | Si se agota |
|---|---|---|---|
| Extracción (por par) | 429 / 5xx / timeout | Backoff interno (SPEC-001) | Par `FAILED`; la corrida termina con error y no dispara el Job |
| Extracción (por par) | 404 (`EMPTY`) | No se reintenta en la corrida; vuelve a pendiente en las corridas siguientes dentro del plazo de SPEC-001 | Dentro del plazo: no es falla y no bloquea el Job. Agotado el plazo en un endpoint obligatorio o en `sessions`: `FAILED` (ver la pregunta de la sección 8 sobre su efecto en el Job) |
| Tarea bronze | Error transitorio | 2 reintentos | Falla el Job + correo |
| Tarea silver | Error de pipeline | 1 reintento | Falla el Job + correo; Gold no se ejecuta |
| Tarea gold | Error de SQL | Sin reintento (error lógico) | Falla + correo |

Regla: Gold nunca se recalcula sobre una Silver que falló, para no publicar resultados incompletos como completos.

## 6. Requerimientos no funcionales específicos
- Tareas encadenadas con dependencias explícitas; nunca más de 5 tareas concurrentes (límite de Free Edition).
- Una sola pipeline Lakeflow activa (límite de Free Edition).
- Timeout por tarea configurado; notificaciones de falla por correo en el Job.
- Todo definido en `resources/` del bundle; nada creado a mano en la interfaz.

## 7. Criterios de aceptación
- **CA-01:** una corrida programada sin carreras nuevas termina con éxito sin disparar el Job.
- **CA-02:** el backfill completo termina con éxito de punta a punta; captura del Job en `evidence/`.
- **CA-03:** una falla inducida (endpoint inexistente o SQL inválido) genera correo con la tarea y el error.
- **CA-04:** si Silver falla, Gold no se ejecuta.
- **CA-05:** reprocesar una sola sesión con `force` no modifica datos de otras sesiones.
- **CA-06:** una corrida con pares `EMPTY` dentro de su plazo y al menos un archivo nuevo termina con éxito y dispara el Job. Test con mocks del manifiesto. [Agregado en 0.2]

## 8. Supuestos y preguntas abiertas
- [SUPUESTO] Frecuencia semanal.
- [PREGUNTA] Efecto de un `FAILED` permanente. Con la regla "un par `FAILED` no dispara el Job", una sola sesión que agote el plazo sin datos en un endpoint obligatorio impediría el Job en todas las corridas siguientes, porque los pares no exitosos vuelven a ser pendientes. Recomendación: distinguir el `FAILED` transitorio (429, 5xx, timeout), que sigue bloqueando, del `FAILED` por agotamiento del plazo, que se informa en el resumen con un código de advertencia, marca la sesión como no procesable y no bloquea al resto. Decidir antes de implementar S2.
- [MEDIDO] Estabilización de los datos de una carrera (Yas Marina, `session_key=11436`, fin 06/12/2026 15:00 UTC según `date_end`). Dos snapshots de `drivers`, `laps`, `stints`, `pit`, `race_control` y `weather`, a ~20 h (07/12 11:26 UTC) y a ~69 h (09/12 12:31 UTC): los seis endpoints dan las mismas filas, el mismo hash crudo y el mismo hash canónico (`evidence/s1/t7_*`). Alcance: una sola carrera y ninguna medición antes de las 20 h; no se sabe si se estabilizan antes, y 24 h es un margen elegido, no un mínimo medido.
- [DECIDIDO] Sólo se extraen sesiones con al menos 24 h desde su fin, y el cron pasa al martes 12:00 UTC. El filtro de 24 h ya está en el extractor (SPEC-001 §4.3, `ingestion/plan.py`); el cron no está implementado.
- [PREGUNTA] ¿Conviene usar un disparador por llegada de archivos en el volumen en lugar de `bundle run` desde Actions? Evaluar disponibilidad en Free Edition.

## 9. Historial
| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 29/11/2026 | Borrador inicial (versión Databricks) |
| 0.2 | 04/12/2026 | Un 404 clasificado como `EMPTY` dentro de su plazo no cuenta como falla ni bloquea el Job (SPEC-001 v0.2); CA-06 agregado; se registran las preguntas sobre el `FAILED` permanente y sobre el margen de 24 h frente a la ejecución semanal |
