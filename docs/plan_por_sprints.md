# Plan por sprints

Sprints semanales de 6–10 horas, sin fecha límite externa. Cada sprint cierra con evidencia funcional en el repositorio, actualización de `03_estado_actual.md` y la rutina de cierre en Claude Code.

**Regla de recorte:** núcleo innegociable = sprints 0 a 5 (con P1), más S7 (P2, P4 y P5) y S9. Se recorta en este orden: los extras, después S8.

**Extras, fuera del núcleo:** P3 (undercut), módulo Snowflake con dbt, MLflow y telemetría (`car_data` y `location`). Se hacen si sobra tiempo, después de S9.

| Sprint | Objetivo | Criterio de aceptación (evidencia) | Fundamentos a estudiar |
|---|---|---|---|
| S0 | Plataformas listas: Databricks Free Edition, catálogo y volumen, herramientas locales y repositorio | `databricks current-user me` responde; catálogo, esquemas y volumen creados; repo en GitHub con CI en verde | Lakehouse, Unity Catalog, serverless, autenticación de la CLI |
| S1 | Exploración de OpenF1, contrato de datos y confirmación de SPEC | `docs/data_contract.md` con volúmenes y nulos medidos; supuestos de SPEC-001 y SPEC-003 confirmados o corregidos | Contratos de datos, granularidad, claves naturales |
| S2 | Ingesta: extractor Python + GitHub Actions + subida al volumen | Una carrera en el volumen con manifiesto; reejecutar no vuelve a llamar a la API; tests con mocks | Idempotencia, backoff, secretos en CI, particionado tipo Hive |
| S3 | Bronze con Auto Loader | Tablas Bronze con linaje; conteo Bronze = registros del manifiesto; segunda corrida no reprocesa archivos | Auto Loader, checkpoints, Delta Lake, evaluación perezosa de Spark |
| S4 | Silver con Lakeflow Declarative Pipelines | Tablas Silver tipadas y únicas por clave; expectativas con métricas; cuarentena con motivo | Expectativas, CDC/MERGE, calidad declarativa |
| S5 | Gold: pérdida en boxes y vueltas limpias/degradación | SQL versionado en `sql/gold/`; resultados exportados; validación contra dos carreras conocidas | Funciones de ventana, modelado dimensional, validación de métricas |
| S6 | Orquestación con Lakeflow Jobs y Asset Bundles desplegados desde CI | Pipeline completo de punta a punta disparado desde GitHub Actions; falla inducida notifica por correo | Jobs, dependencias, reintentos, Asset Bundles, CI/CD |
| S7 | Preguntas (P1, P2, P4 y P5) y tablero de AI/BI | P1 con intervalos y replicabilidad entre años; P2 estimado en Python con validación sobre datos sintéticos; P4 contra los que no pararon; P5 combinando las tres; tablero versionado en el bundle y desplegado desde CI | Diseño de métricas evaluables, inferencia con conglomerados, tableros como código |
| S8 | Capa semántica y MCP | Métricas definidas una sola vez sobre Gold y consultables; servidor MCP expuesto y probado contra las preguntas del núcleo | Capas semánticas, métricas gobernadas, Model Context Protocol |
| S9 | QA y publicación | README como case study; un tercero puede reproducirlo; evidencias enlazadas | Comunicación técnica |
| Extras | P3 (undercut), Snowflake con dbt, MLflow, telemetría | Lo que llegue, después de S9, cada uno con su evidencia | Según el extra |
