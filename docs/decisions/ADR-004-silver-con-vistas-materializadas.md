# ADR-004: Silver con vistas materializadas, sin AUTO CDC ni MERGE

**Fecha:** 2026-12-18 · **Estado:** aceptada

SPEC-003 §7 pedía decidir en un ADR cómo deduplicar Silver ("AUTO CDC / `MERGE` según convenga").

## Decisión
Cada tabla Silver y su cuarentena son **vistas materializadas** de Lakeflow, recalculadas desde Bronze en cada actualización.

## Por qué
- La regla de negocio es "la última extracción de cada (sesión, endpoint) reemplaza a las anteriores", y eso incluye **borrar** lo que la fuente ya no entrega. AUTO CDC y `MERGE` aplican cambios fila a fila; para borrar hay que inferir qué desapareció. Una vista materializada es una función de Bronze: el resultado cae solo de la definición.
- El volumen es chico (70.063 filas en Bronze para 2024 y 2025), así que recalcular cuesta poco.
- Una segunda corrida sin archivos nuevos da lo mismo por construcción (RNF-01).

## Alternativas descartadas
- **AUTO CDC sobre una tabla de streaming:** exige una secuencia de cambios y no resuelve el reemplazo de una extracción completa.
- **`MERGE` a mano:** más código con estado propio que probar y reparar, para un volumen que no lo justifica.

## Costo
Medido en el registro de eventos: sin cambios en Bronze, `checked_*` y `dq_extractions` hacen `NO_OP`, pero Silver y cuarentena recalculan completo (`PLAN_NOT_DETERMINISTIC`, por `_processed_at = current_timestamp()`). Con 70.063 filas la segunda corrida ejecutó en unos 50 s; con cien veces más habría que calcular `_processed_at` aguas arriba o revisar el diseño.
