# ADR-005: Degradación como pendiente dentro del stint, con combustible como parámetro sin fuente

**Fecha:** 2026-12-23 · **Estado:** aceptada

## Decisión
`agg_degradation` ajusta `regr_slope(duración, edad)` por compuesto × circuito × temporada con ambas variables **centradas en la media de su stint** (efectos fijos por stint). Se publican `slope_s_per_lap` (sin corregir) y `slope_fuel_corrected_s_per_lap`, que suma `fuel_effect_s_per_lap` de `model_params`, único lugar donde vive ese valor.

## Por qué
- Sin centrar, MEDIUM da −0,144 s/vuelta; centrada, −0,018 (`evidence/s5/verificacion.md` §6). Las edades altas son de stints largos, de fin de carrera, con menos combustible y pista más rápida.
- Con efectos fijos por stint, la vuelta de carrera y la edad avanzan juntas por construcción (`edad = tyre_age_at_start + vuelta − lap_start`), así que `lap_number` no se puede estimar a la vez: el combustible entra como parámetro.

## Alternativas descartadas
- Pendiente agrupada sin centrar (sesgo de composición, arriba).
- Regresión conjunta con `lap_number` y efectos fijos por piloto y carrera: sí se identifica (la parada reinicia la edad), pero supone un mismo ritmo base entre los stints de un piloto, y cambian el compuesto, el tráfico y el motor. Queda como mejora posible.

## Costo
`fuel_effect_s_per_lap` vale 0 y está marcado `supuesto`: no encontré una fuente pública que pudiera leer con el coeficiente en s/kg (`evidence/s5/validacion.md` §3). Por eso `slope_s_per_lap` **no es degradación pura**: lleva sumado el combustible quemado y la mejora de la pista, y subestima la degradación (HARD da −0,011 en la mediana de las celdas). Sirve para comparar compuestos, no como valor absoluto: el orden SOFT > MEDIUM > HARD sí se ve. Con un valor sustentado se cambia una fila y se recalcula.
