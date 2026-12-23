# S5 · Validación de Gold contra fuentes públicas

Consultado el 23/12/2026.

**CA-03 no se cumplió.** Pide que `fct_pit_loss` coincida en orden de magnitud con valores públicos
para dos circuitos. No encontré una fuente con cifras de pérdida en boxes por circuito que pudiera
abrir y leer (§2), así que no hay comparación que archivar. Lo que sí quedó verificado es la
duración del paso por boxes contra la FIA (§1) y la coherencia interna de la pérdida (§2).

## 1. Duración del paso por boxes, contra la FIA

Fuente: FIA, *Race Pit Stop Summary* del Gran Premio de Austria 2024 (Spielberg, 30/06/2024),
`https://api.fia.com/sites/default/files/2024_11_aut_f1_r0_timing_racepitstopsummary_v01.pdf`.
La columna `DURATION` es el tiempo en el carril de boxes. Se cruzó fila por fila (piloto y vuelta)
con `pitwall.silver.pit_stops.lane_duration`:

| | |
|---|---|
| Paradas en el PDF de la FIA | 45 |
| Paradas de OpenF1 para esa carrera | 45 |
| Coinciden por (piloto, vuelta) | 45 de 45, ninguna de más ni de menos |
| Diferencia OpenF1 − FIA | entre −0,099 s y 0,000 s (media −0,052 s) |
| Mediana | FIA 21,692 s, OpenF1 21,600 s |

OpenF1 publica la misma duración truncada a 0,1 s. Es evidencia de que las filas de `pit` y
`lane_duration` son confiables en esa carrera, y sólo en esa. **No valida la pérdida en boxes.** El
cruce fila por fila no se archiva: el aviso de derechos del PDF no permite reproducir sus datos.

## 2. Pérdida en boxes por circuito

Intenté leer: `flowracers.com/blog/f1-free-pit-stop/` (una tienda de pósters, sin tabla),
`flowracers.com/?p=10084` (404), Sky Sports, F1.com y Michelin (límites de velocidad y consumo de
combustible, sin pérdida por circuito) y los resúmenes oficiales de paradas (tiempos de carril, como
en §1). Un buscador devolvió cifras sueltas de una tabla de flowracers.com que no pude abrir, sin
temporada ni método; **no las uso como referencia**.

Lo que sí se puede decir de la pérdida de Gold, sin fuente externa:
- Mediana de la muestra principal en circuitos sin roja ni lluvia: Sakhir 24,1 s, Monza 25,7 s,
  Spielberg 21,3 s, Hungaroring 20,3 s. Cada una cerca de la mediana de `lane_duration` de su
  circuito (24,8; 24,7; 21,6; 21,7 s), como se espera de una pérdida cuyo orden lo fija el carril.
- Cambiar la línea base por la mediana de cada stint por separado mueve la mediana de la muestra principal de 22,60 a 22,67 s y cada parada 0,5 s (p95 1,8 s; `verificacion.md` §5).
- La muestra principal tiene valores entre 10,8 s y 108,8 s (`verificacion.md` §5). Los extremos
  son incidentes en la vuelta de entrada o de salida: por eso la cifra por circuito es la mediana.
  El mínimo de 10,8 s está sin investigar.

## 3. Corrección por combustible

No hay valor verificado en s/kg. Lo que sí está leído:
- Heilmeier et al., *Appl. Sci.* 10(12):4229, 19/06/2020 (`https://doi.org/10.3390/app10124229`):
  modela un término de combustible en el tiempo de vuelta pero no da coeficiente ni consumo por
  vuelta.
- Michelin Canopy (29/10/2024): un F1 usa unos 100 kg de combustible en una carrera de 300 km. No
  da el efecto en segundos.

Por eso `fuel_effect_s_per_lap` queda en 0 con estado `supuesto` en `model_params` (ADR-005). La
pendiente que se publica como principal es la sin corregir, y no es degradación pura.

## 4. CA-04

`agg_degradation` informa pendiente, vueltas, stints, error estándar y dispersión por celda. Como
chequeo de cordura, el orden de las medianas por compuesto es el esperado: SOFT +0,015, MEDIUM
+0,004 y HARD −0,011 s/vuelta (con el combustible sin corregir).
