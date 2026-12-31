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

## Ampliación (2026-12-30): la alternativa descartada se implementa aparte, como P2

La «regresión conjunta con `lap_number` y efectos fijos por piloto y carrera» que acá quedaba como mejora posible **se implementó** en `src/pitwall/p2.py`, **sin tocar `agg_degradation`**. Las dos conviven: `agg_degradation` sigue siendo la tabla de Gold y P2 es el análisis que responde la pregunta.

**Por qué no reemplaza a `agg_degradation`:** son dos medidas distintas y la relación entre ellas está medida. Sumarle a la pendiente de P2 su coeficiente de vuelta reproduce la de `agg_degradation` con una diferencia mediana de **3 milésimas de segundo** sobre 110 celdas, 80 de ellas dentro de 0,01 s (`evidence/s7/p2.md` §5). O sea que `agg_degradation` mide neumático + combustible + pista todo junto, y P2 separa el neumático. Borrar una por la otra sería perder la comparación que permite explicar las dos.

**Lo que el costo de arriba anticipaba, confirmado:** `slope_s_per_lap` subestima la degradación, y ahora se sabe por cuánto. La mediana de P2 da **+0,05 s/vuelta** contra **−0,01** de `agg_degradation` en HARD, y la diferencia es el coeficiente de vuelta, **−0,057 s/vuelta**, negativo en **las 42 carreras**.

**Lo que no cambia:** `fuel_effect_s_per_lap` sigue en 0 y marcado `supuesto`. El coeficiente de vuelta de P2 **no es el combustible**: es combustible + evolución de la pista, y no se separan con estos datos. Se publica siempre con esa etiqueta y nunca en s/kg.

**El reparo de esta ADR sigue vigente y ahora tiene número.** La objeción era que la regresión conjunta «supone un mismo ritmo base entre los stints de un piloto». Eso sigue siendo cierto y se paga en precisión: la variación independiente de las columnas de edad queda **casi siempre por debajo de 0,30**, los tres intervalos por compuesto se pisan, y el orden SOFT > MEDIUM > HARD se cumple en la mediana pero en **sólo 9 de 26 carreras**. La regresión conjunta identifica los coeficientes, pero con margen ancho.

**Dependencias:** P2 usa `statsmodels` y `numpy` en las versiones que trae preinstaladas la **versión 4 del entorno serverless** (medido en el workspace: `statsmodels 0.14.4`, `numpy 2.1.3`). No se instala nada desde PyPI, así que la lista de dominios no publicada de Free Edition no entra en juego.
