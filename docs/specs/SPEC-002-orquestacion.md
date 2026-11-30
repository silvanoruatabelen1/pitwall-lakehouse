# SPEC-002: Orquestación

**Versión:** 0.1 · **Estado:** borrador · **Relacionada con:** SPEC-000 (RF-11, RF-12, RNF-06), SPEC-001, SPEC-003

## 1. Propósito
Coordinar extracción, carga Bronze, pipeline Silver y construcción de Gold, con reintentos, manejo de fallas y notificaciones.

## 2. Alcance
**Hace:** disparo programado y manual, secuencia de tareas, reintentos, notificaciones, reproceso parametrizado.
**No hace:** lógica de extracción o transformación (SPEC-001 y SPEC-003).

## 3. Disparo y parámetros
- **Programado:** workflow de GitHub Actions semanal (lunes 12:00 UTC) [SUPUESTO: suficiente para carreras de fin de semana].
- **Manual:** `workflow_dispatch` con inputs `seasons`, `endpoints`, `force`, `run_databricks`.
- Si la extracción terminó sin fallas y subió al menos un archivo nuevo (o `force`), el workflow ejecuta `databricks bundle run pitwall_job`.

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

## 8. Supuestos y preguntas abiertas
- [SUPUESTO] Frecuencia semanal.
- [PREGUNTA] ¿Conviene usar un disparador por llegada de archivos en el volumen en lugar de `bundle run` desde Actions? Evaluar disponibilidad en Free Edition.

## 9. Historial
| Versión | Fecha | Cambio |
|---|---|---|
| 0.1 | 29/11/2026 | Borrador inicial (versión Databricks) |
