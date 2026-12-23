# S5 · Validación de Gold contra fuentes públicas (CA-03, CA-04)

Consultado el 23/12/2026. Se compara sólo el orden de magnitud: los métodos difieren (ver abajo).

## 1. Lo que sí está verificado: la duración del paso por boxes

Fuente: FIA, *Race Pit Stop Summary* del Gran Premio de Austria 2024 (Spielberg, 30/06/2024),
`https://api.fia.com/sites/default/files/2024_11_aut_f1_r0_timing_racepitstopsummary_v01.pdf`.
La columna `DURATION` es el tiempo en el carril de boxes.

Se cruzó fila por fila (piloto y vuelta) con `pitwall.silver.pit_stops.lane_duration` de OpenF1:

| | |
|---|---|
| Paradas en el PDF de la FIA | 45 |
| Paradas de OpenF1 para esa carrera | 45 |
| Coinciden por (piloto, vuelta) | 45 de 45, ninguna de más ni de menos |
| Diferencia OpenF1 − FIA | entre −0,099 s y 0,000 s (media −0,052 s) |
| Mediana | FIA 21,692 s, OpenF1 21,600 s |

OpenF1 publica la misma duración truncada a 0,1 s. Es evidencia de que el conjunto de filas de `pit`
y el `lane_duration` son confiables en esa carrera. **No valida la pérdida en boxes**: la FIA no
publica ese número.

## 2. Pérdida en boxes por circuito: sin fuente pública verificada

No encontré una fuente que pudiera abrir y leer con cifras de pérdida en boxes por circuito con
fecha y método:
- `flowracers.com/blog/f1-free-pit-stop/` resultó ser una página de venta de pósters, sin tabla.
- `flowracers.com/?p=10084` devuelve 404.
- Las notas de Sky Sports, F1.com y Michelin leídas sólo traen límites de velocidad o consumo de
  combustible, no pérdida por circuito.
- Los resúmenes oficiales de paradas (FIA/F1.com) dan tiempos de carril, como en §1, no la pérdida.

Lo único con cifras por circuito son fragmentos que devolvió un buscador de una tabla de
flowracers.com que **no pude abrir**: sin temporada, sin método. No es una fuente verificada y lo
cito sólo como orientación:

| Circuito | Fragmento de buscador (sin verificar) | Gold, mediana de la muestra principal | Paradas | Carreras |
|---|---|---|---|---|
| Sakhir (Bahrain) | 24,3 s | 24,1 s (p25 23,0, p75 25,2; 2024: 24,4; 2025: 23,3) | 68 | 2 |
| Monza | 23,7 s | 25,7 s (p25 24,0, p75 27,4; 2024: 26,2; 2025: 24,6) | 48 | 2 |

Los dos circuitos tienen carreras sin bandera roja ni lluvia. El orden de magnitud coincide (24 s
contra 24 s y 25 s contra 24 s); no se puede decir más que eso. En Spielberg y Hungaroring no hay
ninguna cifra pública que contrastar. Sus medianas de Gold (21,3 s y 20,3 s) quedan sin validar.

Por qué sólo vale el orden de magnitud: la tabla del fragmento no dice si mide la pérdida contra una
vuelta lenta o contra una de ritmo, ni si descuenta el efecto de neumáticos nuevos. Gold mide la
vuelta de entrada más la de salida menos dos veces la mediana de las vueltas limpias del mismo piloto
en los stints vecinos.

## 3. Corrección por combustible

No hay valor verificado en s/kg. Lo que sí está leído:
- Heilmeier et al., *Appl. Sci.* 10(12):4229, 19/06/2020 (`https://doi.org/10.3390/app10124229`):
  modela un término de combustible en el tiempo de vuelta pero no da coeficiente ni consumo por
  vuelta.
- Michelin Canopy (29/10/2024): un F1 usa unos 100 kg de combustible en una carrera de 300 km. No
  da el efecto en segundos.

Por eso `fuel_effect_s_per_lap` queda en 0 con estado `supuesto` en `model_params` (ADR-005). La
pendiente que se publica como principal es la sin corregir.
