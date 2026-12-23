# ADR-005: Degradación como pendiente dentro del stint, con combustible como parámetro sin fuente

**Fecha:** 2026-12-23 · **Estado:** aceptada

## Decisión
`agg_degradation` ajusta `regr_slope(duración, edad)` por compuesto × circuito × temporada con ambas variables **centradas en la media de su stint**. Se publican `slope_s_per_lap` (sin corregir) y `slope_fuel_corrected_s_per_lap`, que suma `fuel_effect_s_per_lap` de `model_params`, único lugar donde vive ese valor.

## Por qué
- Sin centrar, MEDIUM da −0,152 s/vuelta; centrada, −0,019. Las edades altas son de stints largos, de fin de carrera, con menos combustible y pista más rápida.
- Dentro de un stint la vuelta de carrera y la edad del neumático avanzan juntas (correlación 1,0): una regresión conjunta con `lap_number` no se puede identificar. Por eso la corrección por combustible es un parámetro y no un coeficiente estimado.

## Alternativas descartadas
- Pendiente agrupada sin centrar (sesgada, ver arriba), regresión conjunta con `lap_number` (no identificable) y un modelo por piloto (pocas vueltas por celda).

## Costo
`fuel_effect_s_per_lap` vale 0 y está marcado `supuesto`: no encontré una fuente pública que pudiera leer con el coeficiente en s/kg (`evidence/s5/validacion.md` §3). La pendiente principal es la sin corregir; con un valor sustentado se cambia una fila y se recalcula.
