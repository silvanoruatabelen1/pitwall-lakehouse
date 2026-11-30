# Pit Wall Lakehouse

**¿Cuánto cuesta parar en boxes en cada circuito, cuánto se degrada cada compuesto y cuándo funciona un undercut?**

Lakehouse en Databricks construido con datos públicos de Fórmula 1 (OpenF1): extracción programada e idempotente en GitHub Actions, ingesta incremental con Auto Loader, arquitectura medallion sobre Delta Lake, calidad declarativa con Lakeflow, SQL analítico y despliegue como código con Databricks Asset Bundles.

> **Estado:** en construcción. La tabla distingue lo implementado de lo previsto.

| Componente | Estado |
|---|---|
| Plataformas y repositorio | Previsto (S0) |
| Contrato de datos OpenF1 | Previsto (S1) |
| Extracción en GitHub Actions → volumen | Previsto (S2) |
| Bronze con Auto Loader | Previsto (S3) |
| Silver con Lakeflow y expectativas | Previsto (S4) |
| Gold: pérdida en boxes y degradación | Previsto (S5) |
| Orquestación con Lakeflow Jobs y bundles | Previsto (S6) |
| Undercut | Previsto (S7) |
| Módulo Snowflake + dbt (opcional) | Previsto (S8) |

## Documentación
- Especificaciones: [docs/specs](docs/specs/README.md)
- Decisiones de arquitectura: [docs/decisions](docs/decisions/)
- Guía de estudio: [docs/guia/index.html](docs/guia/index.html)

## Aclaraciones
Proyecto personal sin fines comerciales, con datos públicos de OpenF1, desarrollado en Databricks Free Edition. No está asociado a la Fórmula 1, la FIA ni ningún equipo, y no representa trabajo para ninguna empresa.
