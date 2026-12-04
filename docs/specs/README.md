# Especificaciones

Desarrollo guiado por especificaciones: ningún componente se implementa sin su especificación, y la especificación es la vara con la que se verifica el código.

| Documento | Qué fija | Estado |
|---|---|---|
| [SPEC-000 Sistema](SPEC-000-sistema.md) | Requerimientos funcionales y no funcionales del sistema | Borrador v0.2 (ninguna SPEC está confirmada: quedan supuestos sin medir) |
| [SPEC-001 Ingesta](SPEC-001-ingesta.md) | Extracción de OpenF1 con GitHub Actions hacia el volumen de Unity Catalog | Borrador v0.2. Sólo el CA-07 tiene código y test (`ingestion/openf1_urls.py`, `tests/test_openf1_urls.py`); el resto de los criterios no está implementado |
| [SPEC-002 Orquestación](SPEC-002-orquestacion.md) | Disparo, Lakeflow Job, reintentos, fallas y alertas | Borrador v0.1 |
| [SPEC-003 Modelo de datos](SPEC-003-modelo-datos.md) | Tablas Bronze, Silver y Gold, granularidad, claves y DER | Borrador v0.2 (hallazgos de S1 incorporados; lo no medido sigue marcado) |
| [Contrato de datos](../data_contract.md) | Diccionario campo por campo y reglas de calidad | Borrador v0.2 (medido en S1 sobre una muestra) |

## Ciclo de vida
1. **Borrador:** se redacta con lo que se sabe; los supuestos se marcan con `[SUPUESTO]`.
2. **Confirmada:** cada supuesto se valida o corrige con evidencia enlazada a `evidence/`.
3. **Implementada:** el código cumple todos los criterios de aceptación y los tests los cubren.
4. **Cambio:** si la implementación revela un error en la especificación, se actualiza en el mismo commit que el código, con una línea en su historial. Código y especificación nunca divergen.

## Convenciones
- Requerimientos con identificador estable (`RF-01`, `RNF-03`, `CA-05`), referenciables desde tests, commits y ADR.
- Criterios de aceptación verificables por un tercero sin interpretación.
- Plantillas en `_plantillas/`.
