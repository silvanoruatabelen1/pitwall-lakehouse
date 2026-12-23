# Confiabilidad de las celdas de `agg_degradation`

Consultas: [`confiabilidad_stints_cortos`](consultas/confiabilidad_stints_cortos.resultado.md),
[`confiabilidad_umbral`](consultas/confiabilidad_umbral.resultado.md) y
[`confiabilidad_error_estandar`](consultas/confiabilidad_error_estandar.resultado.md).

**Stints de 1 o 2 vueltas limpias:** hay 25 de 2.007, repartidos en 21 de las 117 celdas, con 37 de
las 41.372 vueltas (0,09 %). Con menos de 5 vueltas hay 78 stints en 48 celdas. Un stint de una
vuelta no aporta nada a la pendiente (centrada, su edad queda en 0) y uno de dos aporta muy poco: lo
único que hacen es sumar al conteo de `n_stints`.

**Mínimo razonable:** que un stint cuente para `is_reliable` sólo si tiene al menos 5 vueltas
limpias, además de las 60 vueltas y 5 stints que ya se piden por celda. Con ese mínimo las celdas
confiables siguen siendo 90 (con 1, 3 y 5 vueltas por stint: 90; con 8: 89; con 10: 88).

**No lo apliqué.** El cambio no mueve ninguna de las 90 celdas confiables de hoy, así que no baja el
riesgo de publicar pendientes de pocos puntos sobre los datos que hay; sólo cambiaría la definición.
Queda como regla a tener en cuenta si entra otra temporada, donde sí podría marcar la diferencia.

**El riesgo que sí está:** de las 90 celdas confiables, 19 tienen una pendiente que no se distingue
de cero (|pendiente| < 2 errores estándar; 8 de HARD, 8 de MEDIUM, 3 de SOFT), con un error
estándar mediano de 0,003 a 0,007 s/vuelta. `is_reliable` mide cantidad de datos, no precisión. Quien
use la pendiente tiene que mirar `slope_stderr_s_per_lap`, que se publica en la tabla.
