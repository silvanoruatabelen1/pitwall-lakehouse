# Brief — Pit Wall Lakehouse

## Problema de negocio
En Fórmula 1, la decisión de cuándo detenerse en boxes define buena parte del resultado de una carrera. Depende de tres magnitudes que los equipos estiman con datos: cuánto tiempo por vuelta se pierde a medida que el neumático envejece, cuánto cuesta pasar por boxes en cada circuito y cuándo conviene adelantar la parada para superar a un rival con neumáticos nuevos (undercut). El proyecto construye la plataforma de datos que permite estimarlas de forma reproducible con datos públicos.

El caso tiene un análogo industrial directo: la degradación de un consumible bajo carga y la decisión de cuándo reemplazarlo es el mismo problema que el mantenimiento predictivo en la industria automotriz, energética o manufacturera. El case study final explicita ese puente.

## Preguntas
- **P1. Pérdida en boxes:** ¿cuántos segundos cuesta una parada en cada circuito, comparando las vueltas de entrada y salida contra las vueltas limpias del mismo piloto?
- **P2. Degradación:** ¿cuántos segundos por vuelta pierde cada compuesto según circuito, excluyendo vueltas de entrada y salida de boxes y vueltas bajo auto de seguridad o bandera virtual, con corrección por carga de combustible?
- **P3. Undercut:** en los pares de pilotos que pelean por posición, ¿con qué diferencia de tiempo y de edad de neumáticos el que para primero termina adelante?

P1 es el núcleo innegociable del MVP; P3 es lo primero que se recorta.

## Fuente de datos
API pública OpenF1 (`https://api.openf1.org/v1/`). Datos desde 2023; históricos sin autenticación; el contrato de datos cita un límite de 30 solicitudes por minuto (fuente a confirmar: la documentación oficial leída no lo declara). Endpoints: `meetings`, `sessions`, `drivers`, `laps`, `stints`, `pit`, `race_control`, `weather`. `car_data` (telemetría de alta frecuencia) queda fuera del MVP.

## Arquitectura
```
GitHub Actions (programado semanal)
   └─ ingestion/ Python: descubre sesiones, extrae endpoints con backoff, manifiesto de control
        └─ sube JSON.gz a Unity Catalog Volume  /Volumes/pitwall/raw/landing/openf1/...
              └─ dispara Lakeflow Job (Asset Bundle)
                    ├─ Bronze: Auto Loader → tablas Delta (todo como llega + linaje)
                    ├─ Silver: Lakeflow Declarative Pipeline → tipado, dedup, expectativas, cuarentena
                    ├─ Gold: Databricks SQL → pérdida en boxes, vueltas limpias, degradación, undercut
                    └─ Reporte de calidad
Notificaciones: correo ante falla (GitHub Actions y Job) · Despliegue: Asset Bundles desde CI
Módulo opcional final: Gold → Snowflake (trial 30 días) + dbt
```

## Decisiones de partida (a formalizar como ADR)
1. **Databricks Free Edition** como plataforma principal: gratuita, sin vencimiento, alineada con el stack de consultoras.
2. **Extracción fuera de Databricks** (GitHub Actions): el acceso saliente de Free Edition llega a `api.openf1.org` (verificado el 01/12/2026 con una solicitud en un workspace), pero la lista de dominios permitidos no es pública y puede variar, y esperar el límite de tasa consumiría cuota serverless diaria. Separar extracción y transformación permite además reprocesar sin volver a llamar a la API.
3. **Delta Lake + Auto Loader + Lakeflow Declarative Pipelines**: ingesta incremental, `MERGE`/CDC y expectativas de calidad declarativas.
4. **Todo como código con Asset Bundles**: jobs y pipelines versionados y desplegables con un comando; la interfaz sólo se usa para mirar y para la configuración inicial del catálogo.
5. **Raw inmutable con manifiesto de control**: idempotencia a nivel extracción.
6. **Alcance acotado**: carreras principales (`session_name = 'Race'`; las sprints quedan fuera) de 2023–2025 en el MVP, ampliable por parámetros. La temporada 2026 se propone como carga incremental para validar la ingesta programada (pendiente de confirmar).

## Fuera de alcance del MVP
Telemetría `car_data`, carreras sprint, streaming en vivo, modelos de ML (MLflow queda como extensión), tableros complejos.

## Aclaraciones para el README
Proyecto personal sin fines comerciales, con datos públicos no oficiales. No está asociado a la Fórmula 1, la FIA ni ningún equipo. No representa trabajo para ninguna empresa. El repositorio de OpenF1 se distribuye bajo licencia CC BY-NC-SA 4.0 (archivo `LICENSE`, verificado el 04/12/2026); el proyecto es estrictamente no comercial y cita la fuente.
