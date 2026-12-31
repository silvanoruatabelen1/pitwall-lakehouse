# S7 · Paso 0 — ¿alcanzan los datos para P1, P2 y P4?

Sólo lectura. Corrido el 29-30/12/2026 contra `pitwall.gold` y `pitwall.silver` con el perfil
`pitwall` (CLI 1.28.0). No se creó ni modificó ninguna tabla, job ni pipeline, y no se tocó código
del repo.

Cada afirmación lleva su origen: **[MEDIDO]** consulta de este paso, **[CÓDIGO]** leído en
`sql/gold/`, **[DOC]** documentación oficial o del repo, **[HIPÓTESIS]** no comprobado.

## 0. Veredicto por pregunta

| Pregunta | Veredicto | Por qué |
|---|---|---|
| **P1** pérdida en boxes | **Alcanza** | 1 014 paradas en la muestra principal de 2024-2025 y 19 circuitos con muestra en las dos temporadas. El límite es de método (la referencia), no de cantidad. |
| **P2** degradación y combustible | **Alcanza con límites** | 1 143 pares piloto-carrera con 2+ stints limpios, 42,5 % repiten compuesto. Tras descontar piloto×carrera queda 70 % de variación independiente entre vuelta y edad (56 % en HARD): estimable, pero el coeficiente de vuelta no es combustible puro. |
| **P4** ahorro bajo neutralización | **Alcanza con límites** | 197 paradas bajo auto de seguridad y 69 bajo virtual usables en 2024-2025, con 9 a 16 pilotos sin parar por período como referencia. Alcanza **por tipo de neutralización, no por circuito**. |

## 0bis. Dos cosas que hay que frenar antes de implementar

1. **P4 no existe en el diseño vigente.** `docs/brief.md` define P1, P2 y **P3 (undercut)**, y
   `docs/plan_por_sprints.md` pone S7 como «Undercut + extensión opcional MLflow». «P4, ahorro al
   parar bajo neutralización» no figura en ningún documento del repo. Este paso la midió igual
   porque lo pediste, pero **cambiar P3 por P4 es una decisión de alcance tuya** (sección 8). No
   toqué el brief ni el plan.
2. **No hay un archivo «SPEC de Gold».** El diseño de Gold es la **sección 4 de SPEC-003**, que es
   lo que leí. No creé ninguna SPEC nueva.

Además, el modelo candidato de P2 de este paso es textualmente la **alternativa descartada** de
ADR-005 («regresión conjunta con `lap_number` y efectos fijos por piloto y carrera»), que ese ADR
deja como «mejora posible». No es una contradicción, pero si se adopta hay que actualizar ADR-005.

## 0ter. Punto de partida

**[MEDIDO]** `main` local limpio, sin cambios sin commitear, `HEAD` = `origin/main` =
`27b0ddf1b42376d832668cacd149968d1204773e`. Incluye `27b0ddf`.

### Tablas de `pitwall.gold`

| Tabla | Granularidad (una fila es…) | Columnas clave | Filas | Temporadas |
|---|---|---|---|---|
| `model_params` | un parámetro | `name`, `value`, `status` | 11 | — |
| `dim_circuit` | un circuito | `circuit_key`, `races`, `seasons` | 26 | **mezcla** 2024-2026 |
| `race_control_periods` | un período de neutralización | `session_key`, `period_type`, `start_ts`, `end_ts` | 106 | **mezcla** 2024-2026 |
| `fct_clean_laps` | una vuelta limpia | `session_key`, `driver_number`, `lap_number`, `tyre_age`, `compound` | 68 467 | **mezcla** 2024-2026 |
| `fct_pit_loss` | un paso por el carril | `session_key`, `driver_number`, `lap_number`, `pit_loss_s`, `in_main_figure` | 2 586 | **mezcla** 2024-2026 |
| `pit_loss_coverage` | una carrera | `session_key`, `pit_status`, `laps_missing` | 71 | **mezcla** 2024-2026 |
| `agg_degradation` | compuesto × circuito × temporada | `slope_s_per_lap`, `n_laps`, `is_reliable` | 168 | **mezcla** 2024-2026 (desagregada) |
| `agg_pit_loss` | un circuito | `pit_loss_median_s`, `n_stops_main` | 24 | **acotada a 2024-2025** |

**[CÓDIGO]** La única tabla acotada es `agg_pit_loss`, por `pit_loss_first_season` y
`pit_loss_last_season` de `model_params`. `agg_degradation` mezcla temporadas pero las separa en
filas, así que filtrar es trivial. Las cuatro tablas de hechos mezclan sin separar: **toda consulta
de P1, P2 o P4 tiene que filtrar `season` a mano**.

**[MEDIDO]** Períodos por temporada: 2024 → 13 auto de seguridad, 9 virtual, 3 rojas, 1
relanzamiento (14 carreras); 2025 → 17, 13, 1, 1 (18 carreras); 2026 → 16, 28, 4, 0 (22 carreras).

## 1. P1 — pérdida en boxes

### Muestra principal por circuito y temporada **[MEDIDO]**

| Circuito | 2024 | 2025 | 2024+2025 | *2026 (aparte)* |
|---|---|---|---|---|
| Catalunya | 42 | 39 | **81** | *39* |
| Spielberg | 42 | 31 | **73** | *33* |
| Hungaroring | 40 | 29 | **69** | *36* |
| Sakhir | 41 | 27 | **68** | *0* |
| Suzuka | 35 | 21 | **56** | *9* |
| Las Vegas | 37 | 14 | **51** | *1* |
| Yas Marina | 23 | 27 | **50** | *29* |
| Monza | 30 | 18 | **48** | *2* |
| Mexico City | 21 | 26 | **47** | *18* |
| Shanghai | 22 | 24 | **46** | *5* |
| Singapore | 23 | 23 | **46** | *17* |
| Austin | 22 | 20 | **42** | *30* |
| Monte Carlo | 7 | 34 | **41** | *19* |
| Imola | 25 | 11 | **36** | *0* |
| Zandvoort | 26 | 10 | **36** | *0* |
| Baku | 17 | 18 | **35** | *2* |
| Lusail | 6 | 22 | **28** | *30* |
| Jeddah | 5 | 16 | **21** | *0* |
| Miami | 12 | 1 | **13** | *19* |
| Spa-Francorchamps | 34 | 0 | 34 | *8* |
| Melbourne | 31 | 0 | 31 | *2* |
| Interlagos | 0 | 33 | 33 | *0* |
| Montreal | 0 | 29 | 29 | *0* |
| Silverstone | 0 | 0 | 0 | *22* |
| Madring | 0 | 0 | 0 | *13* |
| Kuala Lumpur | 0 | 0 | 0 | *0* |

**Resumen [MEDIDO]:** 26 circuitos. **19 tienen muestra en 2024 y 2025**; de ésos, **4 bajan de 10
paradas en alguna temporada** (Monte Carlo 7 en 2024, Lusail 6 en 2024, Jeddah 5 en 2024, Miami 1 en
2025). Dos sólo 2024 (Spa, Melbourne), dos sólo 2025 (Interlagos, Montreal), dos sólo 2026
(Silverstone, Madring) y uno sin ninguna muestra (Kuala Lumpur).

### Por qué quedan fuera las paradas de 2024-2025 **[MEDIDO]**

| Temporada | Paradas | Válidas | Neutralizadas | Carrera mojada | Consecutivas | Sin cambio de stint | Carril >60 s | **Muestra principal** |
|---|---|---|---|---|---|---|---|---|
| 2024 | 825 | 761 | 138 | 101 | 50 | 8 | 4 | **541** |
| 2025 | 815 | 775 | 225 | 142 | 74 | 38 | 0 | **473** |

Motivos de exclusión: bandera roja 52 (2024), referencia insuficiente 11 + 39, sin vuelta de salida
4, sin duración 1 + 3. Las columnas se solapan: una parada puede ser neutralizada *y* de carrera
mojada.

### Por qué 1 014 en un lado y 1 011 en el otro **[MEDIDO, resuelto]**

No es una discrepancia: son dos poblaciones distintas.

- **1 014** = `count_if(in_main_figure)` con `season BETWEEN 2024 AND 2025`. Es la muestra principal
  completa, la que alimenta `agg_pit_loss`.
- **1 011** = las mismas 1 014 **menos las 3 que no tienen `local_pace_s`**. La consulta
  `evidence/s5/consultas/brecha_ritmo_local.sql` termina en `WHERE in_main_figure AND local_pace_s
  IS NOT NULL`, porque sin ritmo local no hay brecha que medir. El texto de `minimo_perdida.md` y el
  `source` de `baseline_drift_max_s` en `model_params` citan ese 1 011 sin aclarar el filtro.

Las tres paradas sin ritmo local **[MEDIDO]** — `local_pace_s` pide 3 o más vueltas limpias entre
L−3..L−1 y L+2..L+4 **[CÓDIGO]**, y éstas no las juntan:

| Temporada | Circuito | Piloto | Vuelta | Pérdida | Vueltas de referencia | Carril |
|---|---|---|---|---|---|---|
| 2024 | Miami | 44 | 26 | 19,95 s | 47 | 22,1 s |
| 2025 | Zandvoort | 30 | 27 | 78,47 s | 21 | 22,2 s |
| 2025 | Zandvoort | 55 | 27 | 78,57 s | 20 | 29,4 s |

Las dos de Zandvoort, con 78 s de pérdida y carril normal, son un caso a mirar aparte: están
**dentro** de la muestra principal y la mediana no las nota, pero inflan la media y el desvío de ese
circuito.

### Remuestreo propuesto

**Las paradas de una misma carrera no son independientes:** comparten pista, clima, estrategia y los
mismos períodos de neutralización. Tratar 1 014 paradas como 1 014 observaciones subestima el error.

**Recomendación: bootstrap por conglomerados remuestreando carreras.** Para cada circuito, de sus
`n_races_main` carreras se sortean `n` con reposición, se toman **todas** las paradas de las
carreras sorteadas y se recalcula la mediana; 2 000 repeticiones dan el intervalo del 95 % por
percentiles. Así el conglomerado es la carrera, que es la unidad que se repite.

El costo se ve en la tabla de arriba: Jeddah tiene 21 paradas pero **2 carreras**, así que el
remuestreo sortea entre 2 unidades y el intervalo va a salir ancho y escalonado. Eso es correcto: es
la incertidumbre real, no un defecto del método.

*Alternativa descartada:* bootstrap simple sobre paradas. Es una línea de SQL menos y da intervalos
mucho más angostos, pero finge una independencia que no hay.

**Línea base alternativa para la sensibilidad: `local_pace_s`** (ya existe en `fct_pit_loss`
**[CÓDIGO]**: mediana de las vueltas limpias de L−3..L−1 y L+2..L+4). Repetir la cifra por circuito
con `in_lap_duration + out_lap_duration − 2 × local_pace_s` y publicar las dos. **[MEDIDO en S5]** La
mediana global pasa de **22,61 s a 22,38 s** (−0,23 s), la brecha mediana entre ambas referencias es
−0,07 s (p05 −0,98, p95 +1,04) y sólo 9 de 1 011 paradas superan los 2 s. Dicho de otro modo: la
elección de referencia mueve la cifra global menos de un cuarto de segundo, pero en Mónaco mueve
paradas individuales hasta 5 s. Tiene dos límites: usa 3 a 6 vueltas por parada en lugar de todo el
stint, y **no está definida en 3 de las 1 014** paradas.

## 2. P2 — degradación y combustible

Modelo candidato: `lap_duration ~ efecto fijo(piloto × carrera) + lap_number + compound +
compound × tyre_age`.

### Muestra disponible **[MEDIDO]**

Sobre `fct_clean_laps` con SOFT/MEDIUM/HARD y `NOT race_is_wet` (59 747 vueltas en las tres
temporadas; 41 372 en 2024-2025):

| Qué | Valor |
|---|---|
| Pares piloto-carrera | 1 220 |
| …con 2 o más stints limpios | **1 143** |
| …con 2 o más stints de 5+ vueltas limpias | 1 100 |
| …con 3 o más stints | 544 |
| …que **repiten compuesto** en stints distintos | **486 (42,5 % de los de 2+)** |

Que 486 pares repitan compuesto es lo que da identificación *dentro* del par: con el mismo piloto,
la misma carrera y el mismo compuesto en dos stints, la edad se reinicia y la vuelta de carrera no.

### Variación independiente entre vuelta y edad **[MEDIDO]**

Ambas variables centradas en la media de su par piloto-carrera, que es exactamente lo que hace el
efecto fijo:

| Corte | Vueltas | Correlación | **Variación independiente de la edad (1−R²)** | Desvío de la edad | Desvío útil |
|---|---|---|---|---|---|
| **Total centrado** | 59 747 | 0,5518 | **69,6 %** | 9,27 | 7,73 |
| HARD | 29 445 | 0,6669 | **55,5 %** | 9,92 | 7,39 |
| MEDIUM | 21 788 | 0,5065 | **74,4 %** | 8,60 | 7,42 |
| SOFT | 8 514 | 0,3236 | **89,5 %** | 7,70 | 7,28 |
| *Sin centrar (contraste)* | 59 747 | 0,5142 | *73,6 %* | — | — |

**Lectura:** queda el 70 % de la variación de la edad sin explicar por la vuelta de carrera, y el
desvío útil apenas baja de 9,3 a 7,7 vueltas. **El modelo es estimable.** El caso apretado es HARD
(55 %), lógico: el HARD se usa en stints largos que terminan la carrera, así que edad y vuelta
avanzan casi juntas. SOFT es el más cómodo (89 %) porque aparece en stints cortos en cualquier
momento de la carrera.

**Lo que esto no arregla:** el coeficiente de `lap_number` sigue juntando combustible quemado y
evolución de la pista, que avanzan los dos con la vuelta y no se separan con estos datos. Hay señal
para estimarlo, no para interpretarlo como combustible puro. **No debe presentarse como kg/vuelta ni
como corrección de combustible**, y `fuel_effect_s_per_lap` de `model_params` sigue en 0 y marcado
`supuesto` **[CÓDIGO]**.

### Stints que arrancan con neumático usado **[MEDIDO]**

| Temporada | Stints limpios | Nuevos | **Usados** | % usados | Mediana de los usados | Máx. |
|---|---|---|---|---|---|---|
| 2024 | 1 017 | 811 | **206** | 20,3 % | 1 vuelta | 14 |
| 2025 | 990 | 778 | **212** | 21,4 % | 3 vueltas | 13 |
| 2026 | 975 | 854 | **121** | 12,4 % | 3 vueltas | 17 |

Uno de cada cinco stints arranca usado. `fct_clean_laps` ya lo contempla: la edad es
`tyre_age_at_start + vuelta − lap_start`, no `vuelta − lap_start` **[CÓDIGO]**. Cero
`tyre_age_at_start` nulo. Es un dato a favor del modelo: el neumático usado rompe parte del
acoplamiento entre edad y vuelta.

### Nulos y valores raros **[MEDIDO]**

| Temporada | Vueltas | Dur. nula | Edad nula | Edad neg. | Comp. nulo | Carrera mojada | Comp. mojado | Edad | Duración |
|---|---|---|---|---|---|---|---|---|---|
| 2024 | 23 447 | 0 | 0 | 0 | 0 | 2 775 | 1 797 | 1–78 | 67,7–181,1 |
| 2025 | 22 439 | 0 | 0 | 0 | 0 | 1 739 | 763 | 0–71 | 67,9–158,9 |
| 2026 | 22 581 | 0 | 0 | 0 | 0 | 4 206 | 460 | 0–60 | 70,4–199,4 |

Sin nulos ni edades negativas: los filtros de `fct_clean_laps` ya los sacan. Dos cosas a mirar:

- **Edad 0 en 2025 y 2026** (en 2024 el mínimo es 1). Una edad 0 es la primera vuelta de un stint con
  neumático nuevo que **no** está marcada como salida de boxes. **[HIPÓTESIS]** son stints cuyo
  `lap_start` cae en la vuelta siguiente a la salida, el mismo desfase de límites que SPEC-003 ya
  documenta para `fct_pit_loss`. Son pocas y no mueven una pendiente, pero conviene contarlas.
- **Carreras mojadas:** hay que excluirlas con `NOT race_is_wet`, no sólo descartar compuestos
  mojados. En 2024 hay 2 775 vueltas en carreras mojadas y sólo 1 797 con compuesto mojado: casi mil
  vueltas de liso en pista que se seca quedarían adentro si se filtra mal.

### Supuestos que pueden romper el modelo

1. **Mismo ritmo base entre los stints de un piloto** — es el supuesto central del efecto fijo
   piloto×carrera y es exactamente la objeción que ADR-005 le puso a este modelo **[DOC]**. Entre
   stints cambian compuesto, tráfico, modo de motor y daño. No se puede testear con estos datos.
2. **Pendiente lineal en la edad.** El acantilado del neumático no es lineal. Con `tyre_age` hasta 78
   vueltas, una recta mezcla la meseta inicial con la caída final.
3. **Efecto de la vuelta igual para todos** — un solo coeficiente de `lap_number` para toda la
   carrera supone un consumo y una evolución de pista parejos.
4. **Las vueltas limpias no son una muestra al azar.** Se sacan las neutralizadas, las de
   relanzamiento y las de boxes; las que sobreviven en tráfico pesado están sesgadas hacia arriba.

### Recomendación

**Por circuito, con errores agrupados por carrera, y en Python.**

- **Por circuito antes que en conjunto.** La pérdida por vuelta de edad depende del asfalto, las
  curvas y la temperatura; una pendiente única mezcla Mónaco con Monza. **[MEDIDO]** las celdas
  actuales por circuito ya aguantan: mediana de 383 a 408 vueltas y 19 stints por celda, con 45 o 46
  de ~56 celdas marcadas confiables por temporada, y error estándar mediano de 0,005 a 0,007
  s/vuelta.
  *Alternativa descartada:* un solo modelo conjunto con interacción circuito × compuesto × edad. Da
  exactamente lo mismo si se satura la interacción y es más difícil de leer; conviene sólo si hace
  falta un contraste formal entre circuitos.
- **Errores agrupados por carrera** (`session_key`), no por piloto ni por stint. Las vueltas de una
  misma carrera comparten pista, clima y neutralizaciones; el conglomerado tiene que ser la unidad
  que se repite, el mismo criterio que el remuestreo de P1. Con 21 carreras por temporada hay pocos
  conglomerados para la teoría asintótica: usar bootstrap por conglomerados y no la fórmula sandwich.
- **En Python**, con `statsmodels` sobre las vueltas limpias que Spark trae ya filtradas. Son ~41 000
  filas de 2024-2025: entran en memoria sin problema. Da errores agrupados, R², diagnóstico de
  residuos y pruebas conjuntas, nada de lo cual existe en SQL.
  *Alternativa descartada:* todo en SQL con `regr_slope`, como hoy `agg_degradation`. Para una
  pendiente simple está perfecto, pero con efectos fijos piloto×carrera (~1 200 niveles) más
  `lap_number` más interacciones hay que armar la regresión múltiple a mano con álgebra matricial en
  SQL, y los errores agrupados no salen. Sería mucho SQL frágil para rehacer una librería.
  **Consecuencia:** el modelo de P2 **no** reemplaza a `agg_degradation`, que sigue siendo la
  pendiente dentro del stint de ADR-005. Son dos cosas publicadas al lado, no una sustituyendo a
  otra.

## 3. P4 — ahorro al parar bajo neutralización

**[CÓDIGO] Lo primero: hoy `fct_pit_loss` no distingue auto de seguridad de virtual.** Tiene
`under_neutralization` (booleano) y `track_status` con tres valores — `ROJA`, `NEUTRALIZADA`,
`VERDE` — y el CTE `status` colapsa todo lo que no es roja en `period_type <> 'RED_FLAG'`. Para
separarlos hay que volver a cruzar la ventana [inicio de L, fin de L+1] con `race_control_periods`
por `period_type`, que es lo que hice acá. **Una columna `neutralization_type` en `fct_pit_loss` es
el cambio más chico que habilita P4.**

### Paradas por tipo, con lo que se pierde **[MEDIDO]**

Excluyendo bandera roja y carreras mojadas:

| Temporada | Paradas | Bajo auto seg. | Bajo virtual | **Auto seg. usables** | **Virtual usables** | Auto seg.: roja / mojada / inválida | Virtual: roja / mojada / inválida |
|---|---|---|---|---|---|---|---|
| 2024 | 825 | 134 | 45 | **87** | **31** | 17 / 23 / 7 | 0 / 14 / 0 |
| 2025 | 815 | 222 | 41 | **110** | **38** | 0 / 76 / 36 | 0 / 2 / 1 |
| **2024+2025** | 1 640 | 356 | 86 | **197** | **69** | 17 / 99 / 43 | 0 / 16 / 1 |
| *2026 (aparte)* | *939* | *244* | *148* | *134* | *102* | *62 / 31 / 17* | *0 / 43 / 3* |

Se pierden **159 de 356** paradas bajo auto de seguridad en 2024-2025 (45 %) y **17 de 86** bajo
virtual (20 %). La mayor pérdida es por carrera mojada (99 bajo auto de seguridad), lo cual tiene
sentido: la lluvia es justo lo que trae el auto de seguridad. **[MEDIDO]** 15 paradas de 2024 y 11 de
2026 caen bajo los dos regímenes a la vez, porque la ventana de dos vueltas abarca el cambio de uno
al otro: hay que decidir cómo clasificarlas (recomiendo auto de seguridad, el régimen más
restrictivo).

### Por circuito **[MEDIDO]** — 25 circuitos con alguna parada usable

Ninguno junta muestra bajo el mismo régimen en 2024 y 2025. Los únicos con más de 10 en una sola
temporada: Lusail 45 (2024) y 18 (2025) bajo auto de seguridad; Zandvoort 29 (2025); Montreal 17
(2025); Jeddah 14 (2024); Sakhir 14 (2025); Catalunya 14 (2025); Shanghai 15 bajo auto de seguridad y
14 bajo virtual (2024); Imola 16 bajo virtual (2025); Baku 34 (2026) y Monte Carlo 23 (2026).

### Si la referencia es justa dado que todos van lento

**No lo es.** **[CÓDIGO]** `fct_pit_loss` calcula la pérdida siempre igual: `in_lap_duration +
out_lap_duration − 2 × baseline_lap_duration`, donde `baseline_lap_duration` es la mediana de las
vueltas limpias del piloto en los stints adyacentes. Y `fct_clean_laps` **excluye por construcción**
toda vuelta que se solape con un período de neutralización **[CÓDIGO]**. Entonces, para una parada
bajo auto de seguridad, la referencia es el ritmo **en pista verde** de ese piloto: se compara una
vuelta de entrada y una de salida hechas a paso de auto de seguridad contra un ritmo de carrera
normal.

El resultado está inflado y mezcla dos cosas: lo que cuesta el carril de boxes y lo que cuesta ir
detrás del auto de seguridad, que el piloto habría pagado igual sin parar. **Por eso `agg_pit_loss`
las deja fuera de la cifra principal [CÓDIGO]** — y por eso mismo esa cifra no sirve para P4. **P4
necesita una referencia distinta, no un filtro distinto.**

### Contrafactual: pilotos que no pararon **[MEDIDO]**

| Temporada | Régimen | Períodos | Pilotos en pista | Pararon | **No pararon (referencia)** | Referencia por período |
|---|---|---|---|---|---|---|
| 2024 | Auto de seguridad | 13 | 228 | 81 | **147** | 11,3 |
| 2024 | Virtual | 9 | 159 | 16 | **143** | 15,9 |
| 2025 | Auto de seguridad | 17 | 299 | 146 | **153** | 9,0 |
| 2025 | Virtual | 12 | 218 | 31 | **187** | 15,6 |
| *2026* | *Auto de seguridad* | *16* | *304* | *167* | *137* | *8,6* |
| *2026* | *Virtual* | *28* | *534* | *88* | *446* | *15,9* |

**Hay referencia de sobra:** 9 a 16 pilotos por período siguieron en pista sin parar. Ésa es la
comparación correcta para P4 — el que paró contra el que no paró, **dentro del mismo período de la
misma carrera**, no contra el ritmo verde del propio piloto. Bajo virtual la referencia es más
abundante (15 a 16 por período) porque bajo virtual para mucha menos gente.

### Veredicto de P4

**Alcanza por tipo de neutralización, no por circuito.** Con 197 paradas bajo auto de seguridad y 69
bajo virtual en 2024-2025, más 9 a 16 referencias por período, se puede estimar el ahorro medio de
parar bajo cada régimen. Por circuito no: ningún circuito tiene muestra pareada en las dos
temporadas, y el que más junta es Lusail con 45 paradas de una sola carrera de 2024.

**[HIPÓTESIS]** El ahorro debería ser mayor bajo auto de seguridad que bajo virtual, porque el auto
de seguridad agrupa el pelotón y achica la pérdida relativa más que el virtual. No está medido:
medirlo es el trabajo de S7, no de este paso.

## 4. Las vueltas de más de 200 s

DQ-03 pasó de 186 a 384 al sumar 2026 **[DOC, `evidence/s6/prueba_f.md`]**, con 98 vueltas de más de
200 s en 8 carreras de 2026 (contra 36 en 2024 y 10 en 2025).

### Causa **[MEDIDO]**

| Temporada | Largas | **Bajo roja** | Bajo auto seg. | Bajo virtual | Sólo relanzamiento | **Sin neutralización** | Con fila de `pit` | Salida de boxes |
|---|---|---|---|---|---|---|---|---|
| 2024 | 36 | **34** | 1 | 1 | 0 | 0 | 36 | 35 |
| 2025 | 10 | 0 | 0 | 0 | **10** | 0 | 0 | 0 |
| 2026 | 98 | **76** | 1 | 2 | 0 | **19** | 78 | 61 |

**Comprobado: 76 de las 98 son la vuelta en que se detuvo la carrera por bandera roja.** La duración
de la vuelta coincide con la duración de la detención: Monte Carlo roja de 2 213 s y vueltas de 2 128
a 2 265 s; Zandvoort 1 652 s y 1 702 a 1 945 s; Monza 1 877 s y hasta 1 958 s; México 2 338 s y 2 279
a 2 434 s. El cronómetro de la vuelta sigue corriendo mientras los autos están parados en la grilla.
2026 tuvo 4 rojas contra 3 en 2024 y 1 en 2025 **[MEDIDO]**, y ahí está casi todo el salto.

Las 22 restantes, por carrera **[MEDIDO]**:

| Circuito | Vueltas | Pilotos | Duración | Causa |
|---|---|---|---|---|
| Kuala Lumpur (11731) | 1 y 2 | 16 | 201–240 s | **Comprobado:** largada demorada. `race_control` tiene `DELAYED START`, `FORMATION LAP WILL START AT 15:40`, `FORMATION LAP(S) BEHIND SAFETY CAR`, `STARTING PROCEDURE SUSPENDED` y `SAFETY CAR LIGHTS ON` a las 08:28, y `SESSION STARTED` recién a las 08:33. La carrera arrancó detrás del auto de seguridad. |
| Monza (11361) | 5 | 2 | 200–201 s | **Comprobado:** `EXTRA FORMATION LAP` tras el relanzamiento de la roja. |
| Melbourne (11234) | 13 y 34 | 2 | 1 070 y 1 168 s | **[HIPÓTESIS]** no hay ningún mensaje de neutralización. El piloto 18 siguió corriendo hasta la vuelta 43 con 3 paradas: parece una reparación larga en boxes o una detención en pista con regreso. No lo pude determinar con estos datos. |
| Catalunya (11307) | 35 | 1 | 862 s | Sin neutralización registrada. **[HIPÓTESIS]** mismo patrón que Melbourne. |
| Baku (11377) | 36 | 1 | 251 s | Cae entre dos autos de seguridad (desplegado en la vuelta 36). **[HIPÓTESIS]** el cruce por fecha no la atrapa por el desfase entre la vuelta del líder y la del piloto. |

**Por qué `race_control_periods` no marca las de Kuala Lumpur y Monza [CÓDIGO]:** sólo abre
`SAFETY_CAR` con `SAFETY CAR DEPLOYED` y `SC_RESTART` entre `SESSION STARTED` y `ROLLING START`.
`SAFETY CAR LIGHTS ON`, `FORMATION LAP(S) BEHIND SAFETY CAR` y `EXTRA FORMATION LAP` no abren nada, y
ninguna de las dos carreras trae `ROLLING START` — de hecho **2026 tiene 0 períodos `SC_RESTART`**
**[MEDIDO]**, contra 1 en 2024 y 1 en 2025. Es un hueco real de la clasificación, no un error de
datos.

### ¿Afectan a P1, P2 o P4? **[MEDIDO] No.**

| Control | Resultado |
|---|---|
| Vueltas de más de 200 s en `fct_clean_laps` | **0** |
| Paradas de `fct_pit_loss` con vuelta de entrada o salida larga | 120 (37 en 2024, 83 en 2026) |
| …de ésas, en la muestra principal (`in_main_figure`) | **0** |

`fct_clean_laps` filtra `lap_duration BETWEEN 60 AND 200` **[CÓDIGO]**, así que ninguna entra, ni
como vuelta limpia ni como referencia de P1 o P4. De las 120 paradas tocadas, 116 se excluyen por
`bandera_roja` y las 4 válidas quedan fuera por neutralizadas o por otro motivo: **ninguna llega a la
cifra**. **P1, P2 y P4 no están afectadas.** El hueco de `SC_RESTART` sí importa para P4, porque esas
vueltas de formación deberían contar como neutralización y hoy no cuentan.

## 5. Temporada 2026

| Qué | 2024 | 2025 | **2026** |
|---|---|---|---|
| Carreras con vueltas limpias **[MEDIDO]** | 24 | 24 | **23** |
| Vueltas limpias | 23 447 | 22 439 | **22 581** |
| Pares piloto-carrera (secas) | 406 | 407 | **407** |
| Circuitos | 21 | 21 | **19** |
| SOFT / MEDIUM / HARD (vueltas limpias) | 1 493 / 7 620 / 12 537 | 2 704 / 9 266 / 9 706 | **6 549 / 7 288 / 8 284** |
| Carreras mojadas | 3 | 3 | **4** |
| Duración media | 89,02 s | 88,04 s | **90,18 s** |
| Stints por compuesto (crudo) | H 548 / M 489 / S 154 | M 549 / H 410 / S 217 | **S 520 / M 466 / H 393** |
| Paradas en la muestra principal | 541 | 473 | **334** |

**La cobertura alcanza; la comparabilidad no.** 2026 tiene tantas vueltas limpias como 2025, pero:

1. **El uso de compuestos se dio vuelta.** El SOFT pasó de 1 493 vueltas limpias en 2024 y 2 704 en
   2025 a **6 549 en 2026**, y el HARD cayó de 12 537 a 8 284. En stints crudos, 2026 es la primera
   temporada donde el SOFT es el compuesto más usado (520 stints contra 393 del HARD). Comparar «la
   pendiente del SOFT» entre 2025 y 2026 compara dos cosas que se usaron de forma distinta.
2. **Las vueltas son 2,1 s más lentas en promedio** que en 2025.
3. **[DOC]** 2026 estrena reglamento técnico (autos y neumáticos nuevos), así que ni la degradación
   ni la pérdida en boxes tienen por qué ser las mismas magnitudes.
4. **Menos circuitos** (19 contra 21) y 2 nuevos sin historia (Madring, Kuala Lumpur), más
   Silverstone que sólo tiene muestra en 2026.
5. **Más neutralizaciones virtuales:** 28 períodos contra 13 en 2025 **[MEDIDO]**.

**Recomendación: se informa aparte y se usa para contrastar; no entra en las respuestas.**

- **P1:** dejar `pit_loss_first_season` y `pit_loss_last_season` en 2024-2025 y publicar 2026 como
  columna o tabla separada. El diseño ya previó esto **[CÓDIGO]**: la cifra no se mueve hasta que
  alguien amplíe el rango a propósito. Ampliar el rango ahora mezclaría dos reglamentos en una
  mediana.
- **P2:** correr el modelo por temporada, con 2026 como temporada propia. Nunca agrupar 2024-2026 en
  una sola pendiente. El vuelco de compuestos la hace una comparación interesante: el contraste 2025
  contra 2026 por compuesto es un resultado del proyecto, no un problema.
- **P4:** 2026 aporta 134 paradas bajo auto de seguridad y 102 bajo virtual usables, más que 2024 y
  2025 juntas bajo virtual (69). Es tentador sumarla, pero la pérdida en boxes y el ritmo bajo
  neutralización cambiaron con el reglamento. **Recomiendo medir P4 en 2024-2025 y repetir en 2026
  como validación**: si el ahorro relativo se sostiene en tres temporadas y dos reglamentos, la
  conclusión es mucho más fuerte.
- Y hay que decidir qué hacer con **Kuala Lumpur**, que figura como «Bahrain Grand Prix» en
  `dim_circuit` por un dato de origen ya documentado **[DOC, `evidence/s6/prueba_f.md`]** y no tiene
  ninguna parada en la muestra principal.

## 6. Tablero de AI/BI

**AI/BI** = Artificial Intelligence / Business Intelligence, el nombre que Databricks le da a sus
tableros (antes «Lakeview»). **No se creó ningún tablero.**

### Versionado y despliegue con el bundle — **verificado**

**[DOC]** Los tableros se declaran en el bundle bajo `resources: dashboards:`, con el tablero
serializado en un archivo `.lvdash.json` apuntado por `file_path`, más `display_name` y
`warehouse_id`. Se despliegan con `databricks bundle deploy`. Desde un tablero que ya existe en el
workspace se genera el YAML y el `.lvdash.json` con `databricks bundle generate dashboard` (con
`--watch` para seguir los cambios). Si alguien editó el tablero en el workspace después del último
deploy, el deploy **falla a propósito** y hay que pasar `--force` para pisarlo. Si además se usa el
soporte de Git para tableros, hay que excluir los `.lvdash.json` del sync para no duplicarlos.

Fuentes: [Bundle resources](https://docs.databricks.com/aws/en/dev-tools/bundles/resources) ·
[Dashboard developer workflows](https://docs.databricks.com/aws/en/dashboards/automate/) ·
[Version control dashboards with Git](https://docs.databricks.com/aws/en/dashboards/automate/git-support)

### ¿La CLI 1.28.0 lo admite? — **sí, verificado en la máquina [MEDIDO]**

`databricks bundle schema` de la CLI 1.28.0 instalada incluye el recurso `dashboards`, con el tipo
`resources.Dashboard` y estos campos:

`dashboard_id`, `display_name`, `file_path`, `serialized_dashboard`, `warehouse_id`,
`dataset_catalog`, `dataset_schema`, `embed_credentials`, `parent_path`, `path`, `permissions`,
`lifecycle`, `lifecycle_state`, `etag`, `create_time`, `update_time`.

Están `file_path` y `warehouse_id`, que es lo mínimo, y también `dataset_catalog` y `dataset_schema`
(agregados en la CLI 0.283.0 **[DOC]**), que permiten apuntar el mismo tablero a otro catálogo por
target. No hace falta actualizar la CLI.

### Scope del token — **falta uno [DOC]**

Existe un scope **`dashboards`**, descrito como «operaciones relacionadas con tableros de AI/BI» (las
operaciones de Lakeview: listar, crear, publicar). **No está entre los seis scopes inferidos del
token del CI** que SPEC-002 §8 lista: `files`, `authentication`, `workspace`, `jobs`, `pipelines` y
`unity-catalog`.

**Esto se cruza con el auto-scoping pendiente de SPEC-002 §8.** El token
`github-actions-pitwall-ene2027` está en `AUTOSCOPE_STATE_RUNNING` y su ventana de observación
cerraría hacia el 26/01/2027 (estimación del repo) **[DOC]**. Si el CI nunca despliega un tablero
dentro de esa ventana, `dashboards` **no** va a quedar entre los scopes inferidos, y después del
cierre un `bundle deploy` con el recurso de tablero va a fallar nombrando el scope que falta.

**[HIPÓTESIS]** que el scope necesario para desplegar un tablero por bundle sea exactamente
`dashboards`: la documentación no mapea operación de `bundle deploy` a scope, y SPEC-002 §8 ya anota
ese hueco. Lo único verificado es que el scope existe y que no está entre los seis.

Fuentes: [API scopes](https://docs.databricks.com/api/workspace/scopes) ·
[PAT y auto-scoping](https://docs.databricks.com/aws/en/dev-tools/auth/pat)

### ¿Se ve sin cuenta de Databricks? — **no, salvo armando una aplicación [DOC]**

Un tablero publicado **no** se abre con sólo pasar el link. Con el embebido básico, «se le pide al
espectador que inicie sesión en Databricks», salvo que ya tenga una sesión activa en ese mismo
workspace. La única vía documentada para espectadores sin cuenta es el **embebido para usuarios
externos**, que necesita: una aplicación propia que haga de servidor, un service principal con un
secreto y permiso CAN RUN sobre el tablero, tokens por espectador emitidos desde esa aplicación, y un
administrador del workspace que apruebe los dominios donde se va a incrustar.

**[HIPÓTESIS, no documentado para Free Edition]** No encontré documentación que diga si Free Edition
permite service principals con secretos ni la aprobación de dominios. Dado el alcance del proyecto,
**no lo doy por disponible**.

**Consecuencia para el portfolio:** el tablero no puede ser la forma de mostrar el proyecto a alguien
sin cuenta de Databricks. Para eso sirven capturas en `evidence/` y el README. El tablero vale como
evidencia de que el proyecto versiona y despliega tableros como código, que es lo que se evalúa en
una entrevista.

Fuentes: [Embed a dashboard](https://docs.databricks.com/aws/en/dashboards/share/embedding/) ·
[Embedding for external users](https://docs.databricks.com/aws/en/dashboards/share/embedding/external-embed)

## 7. Criterios de aceptación — escritos ANTES de calcular

Ninguno de estos números está calculado todavía. Se fijan ahora para no acomodarlos al resultado.
Cuando se calculen, el resultado se informa **aunque no los cumpla**.

### P1 — pérdida en boxes

| # | Criterio |
|---|---|
| P1-1 | Se publica la mediana por circuito **con intervalo del 95 % por bootstrap de 2 000 repeticiones con la carrera como conglomerado**. |
| P1-2 | Se publica un circuito sólo si tiene **2 o más carreras** y **20 o más paradas** en la muestra principal de 2024-2025. Los que no llegan se listan como insuficientes, con su conteo. No se borran. |
| P1-3 | La cifra se marca **frágil** si el intervalo del 95 % es más ancho que **4 s** o si viene de una sola carrera. |
| P1-4 | **Sensibilidad:** se publica la misma mediana con `local_pace_s` como referencia. Si para algún circuito las dos difieren en más de **1,5 s**, ese circuito se marca sensible a la referencia y se explica por qué. Las 3 paradas sin `local_pace_s` se informan. |
| P1-5 | El informe dice en una línea que la pérdida incluye la vuelta de entrada y la de salida completas, no el tiempo en el carril, y que la mediana de `lane_duration` se publica al lado para que se vea la diferencia. |

### P2 — degradación y combustible

| # | Criterio |
|---|---|
| P2-1 | El modelo se estima **por circuito y temporada**, con efectos fijos de piloto × carrera, y sólo si esa celda tiene **60 o más vueltas limpias**, **5 o más stints** y **3 o más pares piloto-carrera con 2+ stints** (los dos primeros ya son `degradation_min_laps` y `degradation_min_stints` de `model_params`). |
| P2-2 | Se publica el coeficiente de edad **por compuesto**, con error estándar **agrupado por carrera** e intervalo del 95 %. Una celda cuyo intervalo cruza el cero se informa como **no distinguible de cero**, no como pendiente chica. |
| P2-3 | Se publica la **variación independiente (1−R²)** entre vuelta y edad de cada celda. Si baja de **0,30**, la celda se marca **colineal** y su coeficiente de vuelta no se interpreta. |
| P2-4 | El coeficiente de `lap_number` se publica **siempre** con la etiqueta «combustible + evolución de la pista, no separables», y **nunca** en s/kg ni como «efecto del combustible». `fuel_effect_s_per_lap` sigue en 0 y `supuesto` salvo que aparezca una fuente pública verificable. |
| P2-5 | Se informa el **orden entre compuestos** (se espera SOFT > MEDIUM > HARD) y si se sostiene en las dos temporadas y en la mayoría de los circuitos. El orden es el resultado que se defiende; el valor absoluto, no. |
| P2-6 | Se informa el conteo de vueltas con `tyre_age = 0` y el de stints con neumático usado, y si sacarlos mueve algún coeficiente más de **0,01 s/vuelta**. |
| P2-7 | El modelo **no reemplaza** a `agg_degradation`: se publican los dos, con una línea sobre en qué se diferencian. |

### P4 — ahorro bajo neutralización

| # | Criterio |
|---|---|
| P4-1 | La pérdida bajo neutralización **no** usa `baseline_lap_duration`. Usa como referencia a **los pilotos que no pararon en el mismo período de la misma carrera**, y el informe lo dice explícitamente. |
| P4-2 | Se estima **por separado para auto de seguridad y para virtual**, nunca agregados. Las paradas que caen en los dos regímenes se clasifican como auto de seguridad y se cuentan aparte (15 en 2024, 11 en 2026). |
| P4-3 | Un régimen se publica con **30 o más paradas usables** y **5 o más períodos de 3 o más carreras distintas**. Con 197 bajo auto de seguridad y 69 bajo virtual en 2024-2025 los dos deberían pasar; si no pasan, se dice. |
| P4-4 | **Cada referencia necesita 3 o más pilotos sin parar en ese período.** Los períodos que no llegan se excluyen y se cuentan. |
| P4-5 | El resultado se publica **por tipo de neutralización, no por circuito**, y el informe dice que por circuito no alcanza, con la tabla de la sección 3 como prueba. |
| P4-6 | Se informan las paradas perdidas por bandera roja (17) y por carrera mojada (99 bajo auto de seguridad, 16 bajo virtual) **antes** de dar el resultado. |
| P4-7 | Antes de medir se resuelve el hueco de `SC_RESTART` de la sección 4, o se documenta que las vueltas de formación detrás del auto de seguridad no cuentan como neutralización y cuántas paradas toca eso. |

## 8. Riesgos y decisiones que te tocan a vos

| # | Decisión | Recomendación (primero) | Alternativa |
|---|---|---|---|
| D-1 | **¿P4 reemplaza a P3 en S7?** P4 no está en el brief ni en el plan; el plan dice undercut. | **Reemplazarla y escribirlo.** P4 tiene mejor sustento que P3 (266 paradas usables con referencia limpia) y el brief ya marca P3 como «lo primero que se recorta». Corregir `brief.md` y `plan_por_sprints.md` en el mismo commit, sin ADR: es alcance, no una decisión costosa de revertir. | Hacer P3 como estaba planeado y dejar P4 para S9. O las dos, que no entra en un sprint de 6-10 h. |
| D-2 | **¿Se agrega `neutralization_type` a `fct_pit_loss`?** Hoy no separa auto de seguridad de virtual y P4 lo necesita. | **Sí.** Es una columna derivada del cruce que ya existe en el CTE `status`: cambia `bool_or(period_type <> 'RED_FLAG')` por el tipo. No mueve ninguna cifra publicada, porque `in_main_figure` sigue usando `under_neutralization`. Corregir SPEC-003 §4 al cerrar. | Calcularlo en cada consulta de P4, como hice en este paso: no toca Gold pero repite 20 líneas de SQL en cada lugar. |
| D-3 | **¿Se tapa el hueco de `SC_RESTART`?** `SAFETY CAR LIGHTS ON`, `FORMATION LAP(S) BEHIND SAFETY CAR` y `EXTRA FORMATION LAP` no abren período; 2026 tiene 0 `SC_RESTART`. | **Sí, antes de medir P4** (criterio P4-7). Afecta a 18 vueltas comprobadas y, lo que importa, a la clasificación de las paradas de esas carreras. Es el mismo patrón de clasificación por mensaje que SPEC-003 §9 ya documenta como resuelto, así que es agregar mensajes a un `RLIKE`, no rediseñar. | Documentarlo como límite conocido y seguir. Barato, pero deja a P4 midiendo como pista verde vueltas que no lo son. |
| D-4 | **¿2026 entra en las respuestas?** | **No: aparte y como contraste** (sección 5). El reglamento técnico nuevo y el vuelco de compuestos la hacen otra población. | Sumarla para ganar muestra, sobre todo en P4, donde aporta más virtual que 2024 y 2025 juntas. Si elegís esto, hay que mover `pit_loss_last_season` a mano y decirlo en el README. |
| D-5 | **¿P2 en Python?** Rompe el «todo en SQL» de Gold. | **Sí, en Python con `statsmodels`**, como tarea del job que escribe una tabla Gold. No hay forma sana de hacer efectos fijos de 1 200 niveles con errores agrupados en SQL. Merece un **ADR corto**: es una decisión con alternativa real y costosa de revertir. | Todo en SQL, aceptando quedarse sin errores agrupados ni diagnósticos. |
| D-6 | **El scope `dashboards` del token del CI.** Si el auto-scoping cierra sin que el CI haya desplegado un tablero, el deploy falla después. | **Desplegar el tablero por el CI antes de que cierre la ventana** (~26/01/2027), así `dashboards` queda entre los scopes inferidos. Es la opción que no pide decidir nada más y que de paso prueba el camino. | Las opciones (b) a (d) de SPEC-002 §8: fijar los scopes a mano, pausar el auto-scoping o pasar a tokens de 30 días. |
| D-7 | **Las 2 paradas de Zandvoort 2025 con 78 s** de pérdida y carril normal, dentro de la muestra principal. | **Mirarlas antes de publicar P1.** No mueven la mediana, pero sí la media y el desvío de ese circuito, y la cifra publicada incluye ambas. | Dejarlas: la cifra es la mediana y no se entera. |
| D-8 | **Kuala Lumpur figura como «Bahrain Grand Prix»** en `dim_circuit`, por un dato de origen. | **Dejarlo y aclararlo en el informe.** El dato de OpenF1 es ese; corregirlo a mano rompe la trazabilidad a la fuente. No tiene paradas en la muestra principal, así que no afecta a ninguna cifra. | Corregirlo con una tabla de mapeo, que es mantenimiento manual para siempre. |

## 9. Consultas usadas

Se corrieron con un runner de sólo lectura fuera del repo, contra el único SQL warehouse del
workspace, en 7 lotes agrupados para gastar poca cuota. El runner rechaza cualquier sentencia que
contenga `create`, `insert`, `update`, `delete`, `drop`, `alter`, `merge`, `replace`, `grant`,
`truncate` o `copy`. Todas son `SELECT` o `SHOW`.

| Lote | Qué mide | Sección |
|---|---|---|
| `0a`–`0c` | Tablas de Gold, filas, temporadas, períodos por temporada | 0ter |
| `1a`–`1f` | Muestra principal por circuito y temporada, cobertura pareada, 1 014 contra 1 011, motivos de exclusión | 1 |
| `2a`–`2h` | Pares piloto-carrera, colinealidad centrada total y por compuesto, neumático usado, nulos, celdas | 2 |
| `3a`–`3c` | Paradas por tipo de neutralización, por circuito, contrafactual de los que no pararon | 3 |
| `4a`–`4f` | Vueltas largas por carrera, cruce con neutralización y boxes, impacto en Gold, cobertura 2026 | 4, 5 |
| `5a`–`5c` | Duración de las rojas contra las vueltas largas | 4 |
| `6a`–`7b` | Mensajes de `race_control` de las carreras sin explicar, Melbourne, impacto en `fct_pit_loss` | 4 |

Las dos consultas centrales, para poder repetirlas:

```sql
-- 1c: de dónde salen el 1014 y el 1011
SELECT
  count_if(in_main_figure AND season BETWEEN 2024 AND 2025) AS main_2425,
  count_if(in_main_figure AND season BETWEEN 2024 AND 2025
           AND local_pace_s IS NOT NULL) AS main_con_ritmo_local,
  count_if(in_main_figure AND season BETWEEN 2024 AND 2025
           AND local_pace_s IS NULL) AS main_sin_ritmo_local
FROM pitwall.gold.fct_pit_loss;

-- 2b: variación independiente entre vuelta y edad, centradas por piloto-carrera
WITH b AS (
  SELECT lap_number - avg(lap_number) OVER w AS lap_c,
         tyre_age  - avg(tyre_age)  OVER w AS age_c
  FROM pitwall.gold.fct_clean_laps
  WHERE compound IN ('SOFT','MEDIUM','HARD') AND NOT race_is_wet
  WINDOW w AS (PARTITION BY session_key, driver_number))
SELECT count(*) AS vueltas,
       round(corr(lap_c, age_c), 4) AS corr_vuelta_edad,
       round(1 - pow(corr(lap_c, age_c), 2), 4) AS variacion_independiente
FROM b;
```

Para separar auto de seguridad de virtual (lote `3a`) hay que reconstruir la ventana `[inicio de L,
fin de L+1]` y cruzarla con `race_control_periods` por `period_type`, porque `fct_pit_loss` sólo
guarda `under_neutralization`. Ese SQL es la razón de la decisión **D-2**.

---

# Correcciones tras la revisión

Escrito el 30/12/2026, **antes de calcular ningún resultado de P1**. Lo de arriba no se borra: esta
sección dice qué criterio queda sin efecto y por qué. Donde un criterio nuevo reemplaza a uno viejo,
se nombra el viejo.

## C-0. Qué se verificó antes de corregir

**[MEDIDO]** Las tres correcciones estructurales son correctas:

| Qué | Resultado |
|---|---|
| Carreras por circuito y temporada | **1 en todas las celdas**, las tres temporadas (24, 24 y 23 celdas; máximo 1). |
| Circuitos con más de 2 carreras en la muestra principal de 2024-2025 | **Ninguno.** |
| Pilotos por celda de `agg_degradation` | 1 a 22: **una celda circuito-temporada es una sola carrera**. |
| Lusail bajo auto de seguridad en 2024-2025 | **63 de 197** paradas usables (134 sin Lusail). |
| Circuitos de la sección 5 (21 / 21 / 19) | Son **sólo carreras secas**. Los circuitos totales son 24, 24 y 23. |

Así que **el remuestreo de carreras por circuito de la sección 1 estaba mal**: con una carrera por
temporada, un circuito de 2024-2025 tiene 2 carreras y sortear entre 2 unidades no produce un
intervalo informativo. La corrección va abajo.

## C-1. P1 — reemplaza a P1-1 y P1-3

| # | Criterio |
|---|---|
| **P1-1b** | Por circuito se publica, **para 2024 y para 2025 por separado**: mediana, cantidad de paradas e intervalo del 95 %, más **la diferencia entre los dos años**. El intervalo se obtiene remuestreando **paradas dentro de esa carrera** y se rotula explícitamente **«variación dentro de esa carrera, no entre años»**: con una sola carrera por circuito y temporada no mide variabilidad entre años, y presentarlo como si lo hiciera sería engañoso. |
| **P1-1c** | La **cifra global** (todos los circuitos juntos) sí lleva intervalo del 95 % **remuestreando carreras**, que ahí sí son 42 unidades y no 2. |
| **P1-3b** | Un circuito es **frágil** si cumple alguna: tiene un solo año con muestra, tiene **menos de 10 paradas** en alguno de los dos años, o la **diferencia entre años supera los 2 s**. |
| **P1-6** | **Replicabilidad entre años**, sobre los circuitos con **10 o más paradas en cada año**: replica si la **mediana de las diferencias absolutas entre años es de 1,5 s o menos** **y** la **correlación de Spearman entre las medianas de 2024 y las de 2025 es de 0,6 o más**. **Los dos umbrales los elegimos nosotros**: no salen de ninguna fuente ni de una prueba estadística, son el corte que nos parece razonable para decir «la cifra de un circuito se sostiene de un año al otro». **Se informa el resultado aunque no se cumpla.** |

Siguen vigentes **P1-2**, **P1-4** y **P1-5** tal como están arriba.

*Por qué la correlación de Spearman y no la de Pearson:* Spearman compara el **orden** de los
circuitos (que Mónaco esté entre los más caros y Monza entre los más baratos) en lugar de los valores
exactos, así que una cifra rara de un circuito no la arrastra. Para «¿el ranking se sostiene?» es la
que corresponde.

## C-2. P2 — sólo criterios, no se implementa en este bloque

| # | Criterio |
|---|---|
| **P2-1b** | **La unidad de análisis es la carrera.** Dentro de cada carrera se estima con errores **agrupados por piloto**; después se resume **por compuesto entre carreras, remuestreando carreras**. Reemplaza el «errores agrupados por carrera» de la recomendación de la sección 2: **[MEDIDO]** una celda circuito-temporada es una sola carrera, así que no hay más de un conglomerado y agrupar por carrera dentro de ella no define nada. |
| **P2-3b** | La **variación independiente de la edad** se recalcula **por carrera**, sólo **2024-2025**, descontando **todas las demás variables del modelo, incluido el compuesto** — no sólo el efecto de piloto. La cifra de 69,6 % de la sección 2 descuenta únicamente piloto×carrera y por eso es **optimista**: no es el número que decide si el modelo se sostiene. |
| **P2-8** | **Filtro de vueltas lentas fijado de antemano:** se conservan las vueltas de hasta el **107 % de la mediana de ese piloto en esa carrera**. Se publica **también el resultado sin filtro**, para que se vea cuánto depende del corte. El umbral se fija ahora, antes de ver ningún coeficiente. |
| **P2-9** | Antes de tocar datos reales, el código tiene que **recuperar coeficientes conocidos sobre datos sintéticos**: se generan vueltas con una degradación y un efecto de vuelta puestos a mano y el ajuste tiene que devolverlos dentro de su intervalo. Si no los recupera, el código está mal y no se usa. |
| **P2-10** | Se informa **en cuántas carreras el coeficiente de la vuelta sale negativo**, que es lo esperado: a medida que avanza la carrera el auto pierde combustible y la pista mejora, así que la vuelta debería restar tiempo. Un signo positivo mayoritario sería señal de que el modelo está mal planteado. |

## C-3. P4 — sólo criterios, no se implementa en este bloque

| # | Criterio |
|---|---|
| **P4-2b** | **El régimen se asigna por el instante de entrada al carril de boxes**, no por cualquier superposición de las dos vueltas con un período. Reemplaza a P4-2. La muestra **hay que recontarla**: los 197 y 69 de la sección 3 se midieron con el criterio viejo y van a bajar. Esto también disuelve el problema de las paradas que caían en dos regímenes a la vez (15 en 2024, 11 en 2026): con un instante único, el régimen es uno solo. |
| **P4-1b** | Se compara **la suma de las mismas dos vueltas** (entrada y salida) del que paró contra la de **pilotos de la misma carrera que no pararon en esas vueltas**, con un **mínimo de 3 referencias**. Reemplaza a P4-1 y a P4-4: la referencia ya no es el ritmo verde propio ni un promedio del período, son las mismas dos vueltas corridas por otros. |
| **P4-8** | **Ahorro = pérdida en verde de P1 del mismo circuito − pérdida bajo neutralización.** Queda escrito como fórmula antes de calcular nada, y hace que P4 dependa de P1 por construcción. |
| **P4-9** | Se resume **primero por carrera y después entre carreras**, nunca juntando todas las paradas en una bolsa. **[MEDIDO] Lusail aporta 63 de las 197 paradas** bajo auto de seguridad de 2024-2025: se publica **también el resultado sin Lusail**, porque si no un solo circuito manda sobre la cifra. |
| **P4-5b** | Reemplaza a P4-5 en un punto de hecho: la frase **«ningún circuito tiene muestra pareada en las dos temporadas» de la sección 3 es incorrecta**. **[MEDIDO] Lusail tiene 45 paradas bajo auto de seguridad en 2024 y 18 en 2025**, que es muestra pareada. Lo correcto es: es el **único** circuito con muestra pareada bajo el mismo régimen, y por eso el resultado se publica por tipo de neutralización y no por circuito — y por eso mismo se publica también sin Lusail. |

## C-4. Qué se corrige de los hechos ya publicados

Correcciones a afirmaciones de las secciones de arriba, con su evidencia en la sección «Conciliación
de números» que sigue:

1. **Sección 3, «ningún circuito tiene muestra pareada»:** incorrecto. Lusail la tiene (45 y 18).
2. **Secciones 3 y 4, total de paradas de 2024-2025:** la tabla de P4 dice 1 640 y el total real de
   `fct_pit_loss` es **1 646**. La diferencia es de la consulta, no de los datos.
3. **Sección 5, «Circuitos 21 / 21 / 19»:** son circuitos **con carreras secas**, no todos los del
   calendario, que son 24, 24 y 23.
4. **Sección 4, «P1, P2 y P4 no están afectadas»:** sigue en pie para las vueltas de más de 200 s,
   pero **no prueba** que no entren vueltas lentas de **menos** de 200 s corridas bajo un régimen que
   `race_control_periods` no reconoce. Eso se mide en la Parte C de este bloque, no está medido acá.

---

# Conciliación de números

Medido el 30/12/2026. Resuelve los cuatro puntos de la Parte B del bloque 1.

## B-1. 1 640 contra 1 646 paradas en 2024-2025

**[MEDIDO] El total real es 1 646.** `fct_pit_loss` tiene 1 646 filas de 2024-2025 y
`pitwall.silver.pit_stops` tiene exactamente las mismas 1 646 en carreras de esas temporadas: Gold no
pierde ni agrega ninguna. El 1 646 de S5 es el correcto.

**El 1 640 es un error de mi consulta del paso 0, no de los datos.** La consulta que separa auto de
seguridad de virtual (lote `3a`) reconstruye la ventana de la parada con un `JOIN` a
`pitwall.silver.laps` para tomar `date_start` de la vuelta de entrada. Ese `JOIN` es interno, así que
**una parada cuya vuelta de entrada no existe como fila en `laps` se cae de la cuenta**.

Son 7 paradas en total **[MEDIDO]**, 6 de ellas en 2024-2025:

| Temporada | Circuito | Sesión | Piloto | Vuelta | Motivo de exclusión |
|---|---|---|---|---|---|
| 2025 | Miami | 10033 | 5 | 19 | `sin_vuelta_de_salida` |
| 2025 | Miami | 10033 | 18 | 20 | `sin_vuelta_de_salida` |
| 2025 | Miami | 10033 | 6 | 22 | `sin_vuelta_de_salida` |
| 2025 | Miami | 10033 | 31 | 23 | `sin_vuelta_de_salida` |
| 2025 | Miami | 10033 | 55 | 25 | `sin_duracion_de_entrada` |
| 2025 | Miami | 10033 | 12 | 25 | `sin_duracion_de_entrada` |
| *2026* | *Melbourne* | *11234* | *18* | *46* | *`sin_vuelta_de_salida`* |

**Las 6 son de Miami 2025**, la carrera que SPEC-003 §4 ya documenta como la que **pierde 24 de 57
vueltas por piloto en la propia fuente**. No hay vuelta de entrada que buscar porque OpenF1 no la
publicó.

**Consecuencia:** ninguna. Las 7 ya estaban excluidas por `exclusion_reason` y ninguna podía entrar en
la muestra principal. Pero la tabla de la sección 3 dice «Paradas 825 / 815» cuando lo correcto es
**825 / 821**, y el total **1 646**. Las columnas de régimen de esa tabla cuentan sobre 1 640.

## B-2. Las neutralizadas de P1 (138 y 225) contra las de P4

**No se contradicen: cuentan cosas distintas.** Reconstruyendo el tipo de régimen sobre exactamente
las mismas filas, la suma cierra al número **[MEDIDO]**:

| Temporada | P1: `is_valid AND under_neutralization` | De ésas, auto de seguridad | De ésas, virtual | En los dos a la vez | Sin tipo reconstruido |
|---|---|---|---|---|---|
| 2024 | **138** | 108 | 44 | 14 | **0** |
| 2025 | **225** | 186 | 39 | 0 | **0** |

108 + 44 − 14 = **138**. 186 + 39 − 0 = **225**. Cierra exacto y no queda ninguna parada
neutralizada sin tipo, así que la reconstrucción del régimen no inventa ni pierde nada.

La diferencia con la tabla de P4 (134 y 45 en 2024; 222 y 41 en 2025) es el filtro:

- La columna **«Neutralizadas» de la tabla de P1** cuenta sólo paradas **válidas**
  (`is_valid`, es decir con pérdida calculable).
- Las columnas **«Bajo auto seg.» y «Bajo virtual» de la tabla de P4** cuentan **todas** las paradas
  del régimen, válidas o no. En 2024: 166 neutralizadas en total contra 138 válidas **[MEDIDO]**.
- Las columnas **«usables»** de P4 además sacan bandera roja y carreras mojadas.

Son tres poblaciones encajadas, no tres mediciones del mismo número. Lo que faltaba en el paso 0 era
decirlo.

## B-3. Los 21 / 21 / 19 circuitos de la sección 5

**[MEDIDO] Confirmado: son sólo carreras secas.** Los circuitos de cada temporada con carreras
terminadas son **24, 24 y 23**; los que tienen al menos una vuelta limpia en carrera **seca** son
**21, 21 y 19**, y da lo mismo exigir además compuesto liso. La diferencia son las carreras mojadas:
3, 3 y 4. La fila de la sección 5 debería decir «circuitos con carrera seca».

## B-4. Zandvoort 2025, vuelta 27, pilotos 30 y 55 — **hay un incidente registrado**

**[MEDIDO] No las excluí y no las excluyo.** Esto es lo que hay:

| Piloto | Vuelta 27 | ¿Paró en la 27? | Carril |
|---|---|---|---|
| **30** | **124,5 s** | sí | 22,2 s |
| **55** | **123,4 s** | sí | 29,4 s |
| Los otros 17 | 74,6 a 79,2 s | no | — |

Las dos vueltas anómalas son de los **únicos dos pilotos que pararon en esa vuelta**, y duran unos 47
s más que las de todos los demás. El carril de boxes fue normal en los dos casos, así que el tiempo
no se perdió en el carril.

**En `race_control` de esa carrera aparece, comprobado:**

| Vuelta del líder | Mensaje | Hora |
|---|---|---|
| 26 | `SAFETY CAR IN THIS LAP` | 13:37:09 |
| 26 | `TRACK CLEAR` | 13:38:27 |
| **29** | **`TURN 1 INCIDENT INVOLVING CARS 55 (SAI) AND 30 (LAW) NOTED`** | **13:41:29** |
| 31 | `FIA STEWARDS: TURN 1 INCIDENT INVOLVING CARS 55 (SAI) AND 30 (LAW) UNDER INVESTIGATION` | 13:44:12 |
| 31 | `VIRTUAL SAFETY CAR DEPLOYED` | 13:44:35 |

**Dirección de carrera registró un incidente en la curva 1 entre exactamente esos dos autos, el 55 y
el 30.** Son los mismos dos de las vueltas anómalas. El mensaje figura en la vuelta 29, pero
SPEC-003 §4 ya documenta que **el `lap_number` de un mensaje es el del líder, no el de cada piloto**,
y que los mensajes de incidente llegan con demora: el incidente pudo ocurrir en su vuelta 27.

**Por qué quedaron marcadas como pista verde:** sus vueltas 27 arrancan a las 13:38:38, **11 segundos
después** del `TRACK CLEAR` y 89 segundos después del `SAFETY CAR IN THIS LAP` que cierra el período.
`race_control_periods` cierra el auto de seguridad en ese mensaje **[CÓDIGO]**, así que la ventana de
la parada ya no se solapa con ningún período y `track_status` da `VERDE`. Y como el resto del pelotón
ya corría a 74-79 s, que es ritmo normal de Zandvoort, la pista efectivamente estaba verde: **lo
anómalo son estos dos autos, no la pista**.

**Conclusión [MEDIDO + CÓDIGO]:** la pérdida de 78 s es un dato válido de una parada **contaminada
por un incidente entre los dos autos**, no un error de datos ni un problema de la clasificación de
neutralizaciones. Es el mismo tipo de caso que el mínimo de 10,8 s de Mónaco de S5: el método mide
bien lo que le pedimos, y lo que le pedimos no contempla que el auto chocó.

### Regla general propuesta (no aplicada)

**No la aplico en este bloque.** La propongo para que la decidas:

> Marcar (no excluir) una parada con `incident_suspected` cuando la vuelta de entrada o la de salida
> supere la referencia del piloto en **más de 30 s** sin que lo expliquen ni el carril
> (`lane_duration`) ni un período de neutralización.

- **A favor:** es una regla por umbral, del mismo tipo que `lane_over_60s` y `baseline_drift`, que ya
  existen; marca y no borra, así que no cambia ninguna cifra publicada; y hace visible un caso que
  hoy sólo se descubre mirando a mano.
- **En contra:** 30 s es un umbral elegido sin sustento, como `baseline_drift_max_s`. Y cruzar con
  los mensajes de `race_control` que nombran el número de auto sería más preciso, pero el
  `lap_number` del mensaje es el del líder, así que atribuirlo a la vuelta correcta de cada piloto
  pide trabajo que todavía no está hecho.
- **Lo que sí hace falta igual:** la cifra de un circuito es una mediana y estas dos paradas no la
  mueven, pero sí mueven la **media** y el **desvío** que `agg_pit_loss` publica al lado. Eso es lo
  que conviene decidir, más que la regla.

---

# Base de Gold (bloque 1, parte C)

## C-5. Tipo de neutralización en `fct_pit_loss` — hecho

Se agregaron a `sql/gold/04_fct_pit_loss.sql` cinco columnas, todas informativas:

| Columna | Qué dice |
|---|---|
| `window_safety_car`, `window_virtual_safety_car`, `window_sc_restart` | Si la ventana [inicio de L, fin de L+1] toca cada tipo de período. |
| `neutralization_window` | El tipo de la ventana, con el más restrictivo primero: `RED_FLAG` > `SAFETY_CAR` > `VIRTUAL_SAFETY_CAR` > `SC_RESTART` > `GREEN`. |
| `neutralization_at_entry` | El régimen **en el instante de entrada al carril** (`pit.date - lane_duration`). Es el que pide el criterio P4-2b. |

**`in_main_figure`, `pit_loss_s` y `track_status` no cambian.**

### Antes y después con `SELECT`, sin escribir nada **[MEDIDO]**

El SQL nuevo se corrió como `SELECT` contra el warehouse y se comparó fila por fila con la tabla
viva. **No se escribió ninguna tabla.**

| Control | Resultado |
|---|---|
| Filas | 2 586 nuevas contra 2 586 actuales |
| Filas que cambian en `pit_loss_s`, `in_main_figure`, `track_status`, `exclusion_reason`, `baseline_lap_duration`, `under_neutralization`, `local_pace_s` o `is_valid` | **0** |
| Muestra principal 2024-2025 | 1 014 contra 1 014 |
| Mediana 2024-2025 | 22,6095 s contra 22,6095 s |

**Ninguna cifra de 2024-2025 cambia.** El cambio es puramente aditivo, así que no hay nada que frenar
por este lado.

### Lo que muestran las columnas nuevas **[MEDIDO]**

| Temporada | Ventana | Entrada | Paradas | Válidas | En la muestra |
|---|---|---|---|---|---|
| 2024 | GREEN | GREEN | 625 | 623 | 541 |
| 2024 | SAFETY_CAR | SAFETY_CAR | 110 | 101 | 0 |
| 2024 | RED_FLAG | RED_FLAG | 51 | 0 | 0 |
| 2024 | VIRTUAL_SAFETY_CAR | VIRTUAL_SAFETY_CAR | 16 | 16 | 0 |
| 2024 | **VIRTUAL_SAFETY_CAR** | **GREEN** | **14** | **14** | 0 |
| 2024 | **SAFETY_CAR** | **GREEN** | **7** | **6** | 0 |
| 2024 | SAFETY_CAR | VIRTUAL_SAFETY_CAR | 1 | 1 | 0 |
| 2024 | RED_FLAG | SAFETY_CAR | 1 | 0 | 0 |
| 2025 | GREEN | GREEN | 558 | 550 | 473 |
| 2025 | SAFETY_CAR | SAFETY_CAR | 214 | 178 | 0 |
| 2025 | VIRTUAL_SAFETY_CAR | VIRTUAL_SAFETY_CAR | 31 | 30 | 0 |
| 2025 | **VIRTUAL_SAFETY_CAR** | **GREEN** | **10** | **9** | 0 |
| 2025 | **SAFETY_CAR** | **GREEN** | **8** | **8** | 0 |
| *2026* | *GREEN / SAFETY_CAR / VSC / RED_FLAG* | *igual* | *518 / 173 / 99 / 91* | *501 / 155 / 94 / 0* | *334 / 0 / 0 / 0* |
| *2026* | *VIRTUAL_SAFETY_CAR* | *GREEN* | *43* | *40* | *0* |
| *2026* | *SAFETY_CAR* | *GREEN* | *7* | *7* | *0* |

**El criterio P4-2b cambia la muestra de verdad:** en 2024-2025 hay **39 paradas** cuya ventana toca
una neutralización pero que **entraron al carril con la pista verde** (14 + 7 + 10 + 8). Con el
criterio viejo contaban como neutralizadas; con el nuevo, no. Es el caso de Zandvoort 2025 de la
sección anterior, y ahora se ve en una columna en vez de descubrirse a mano.

Contando por el instante de entrada y antes de sacar carreras mojadas, 2024-2025 queda con **279
paradas válidas con entrada bajo auto de seguridad** (101 + 178) y **47 bajo virtual** (16 + 1 + 30).
El recuento definitivo de P4, ya sin mojadas, es trabajo del bloque 3.

### Pruebas

Seis pruebas nuevas en `tests/test_gold_sql.py`, con el **mismo SQL** corriendo en Spark local sobre
Silver sintético: parada en verde, bajo auto de seguridad, bajo virtual, la roja ganando sobre el
auto de seguridad, que `in_main_figure` no se mueve, y el caso que separa las dos columnas — un auto
de seguridad que **termina antes de que el piloto entre al carril**, donde la ventana da `SAFETY_CAR`
y la entrada da `GREEN`.

## C-6. El hueco de `SC_RESTART` — medido y **frenado**

### Tenías razón: sí entran vueltas lentas de menos de 200 s **[MEDIDO]**

La afirmación del paso 0 («ninguna vuelta de más de 200 s entra en `fct_clean_laps`») es cierta pero
no alcanzaba. Comparando cada vuelta limpia contra la mediana de su propio stint:

| Temporada | ¿Carrera con mensajes candidatos? | Vueltas limpias | Más de 10 % lentas | % | Más de 30 % lentas |
|---|---|---|---|---|---|
| 2024 | no | 22 535 | 92 | 0,41 | 20 |
| 2024 | sí | 912 | 12 | 1,32 | 0 |
| 2025 | no | 19 706 | 12 | 0,06 | 3 |
| 2025 | sí | 2 733 | 7 | 0,26 | 0 |
| **2026** | **no** | 15 559 | 30 | 0,19 | 3 |
| **2026** | **sí** | **7 022** | **79** | **1,13** | **50** |

En 2026, las carreras con mensajes de arranque o relanzamiento detrás del auto de seguridad tienen
**50 vueltas limpias más de 30 % lentas**, contra 3 en el resto. Y los grupos grandes son
inconfundibles **[MEDIDO]**:

| Temporada | Circuito | Vuelta | Pilotos | Duración | Ratio contra su stint |
|---|---|---|---|---|---|
| 2026 | Monza | 6 | **21** | 125,5–167,8 s | **1,70** |
| 2024 | Suzuka | 3 | **15** | 132,6–172,9 s | **1,56** |
| 2026 | Monte Carlo | 70 | **15** | 143,7–167,3 s | **2,06** |
| 2026 | Zandvoort | 5 | 6 | 134,9–145,9 s | 1,81 |
| 2026 | Kuala Lumpur | 2 | 4 | 180,6–199,4 s | 1,65 |

Son **vueltas de formación y de relanzamiento que entran como vueltas limpias**. La regla actual
descarta sólo **la primera** vuelta de cada piloto después del fin del período **[CÓDIGO]**, y cuando
hay una vuelta de formación extra (`EXTRA FORMATION LAP` en Monza, `SAFETY CAR LIGHTS ON` en
Zandvoort y Kuala Lumpur) la segunda también sale lenta y se queda adentro.

Dónde aparecen los mensajes candidatos **[MEDIDO]**: `SAFETY CAR LIGHTS ON` 6 veces en 5 carreras de
2026 y ninguna antes; `EXTRA FORMATION LAP` 4 en 3 carreras de 2026; `FORMATION LAP(S) BEHIND SAFETY
CAR` 2 en 2025 y 1 en 2026; `ROLLING START` 1 en 2024 y 1 en 2025. **Es un fenómeno de 2026**: los
mensajes nuevos aparecen con el reglamento nuevo.

### Impacto sobre P1 en 2024-2025: **nulo en la mediana** **[MEDIDO]**

| Control | Resultado |
|---|---|
| Vueltas limpias de 2024-2025 | 45 886 |
| Más de 10 % lentas | 123 (0,27 %), en 96 stints |
| Más de 30 % lentas | 23, en 23 stints |
| Paradas de la muestra principal cuya referencia incluye alguna vuelta lenta | **37 de 1 014** |
| Paradas cuya referencia cambiaría al sacarlas | 35 |
| **Mediana de 2024-2025** | **22,61 s antes y 22,61 s después** |
| Cambio mediano de la referencia | **0,0 s** |

### Por qué freno

**No toco `race_control_periods` ni `fct_clean_laps` en este bloque.** Tres razones:

1. **La ventana correcta no es obvia.** Probé la más directa — desde `SESSION STARTED` hasta el
   `SAFETY CAR LIGHTS OFF` o `ROLLING START` siguiente — y en México 2026 dio una ventana de **7 677
   s** que se come casi toda la carrera, con 954 vueltas limpias y 58 paradas adentro **[MEDIDO]**.
   Una regla que puede tragarse una carrera entera no se mete sin diseñarla con cuidado.
2. **`fct_clean_laps` es insumo de todo.** Alimenta la referencia de P1, la degradación de P2 y la
   referencia de P4. Un cambio ahí mueve las tres a la vez, y el bloque 1 es P1.
3. **Para P1 no cambia nada** (tabla de arriba), así que no bloquea este bloque. **Para P2 sí
   importa mucho**: 21 pilotos con vueltas 70 % más lentas en Monza 2026 son veneno para una
   pendiente de degradación.

**Lo que hace falta decidir, en el bloque 2 y no acá:** si la regla es por mensaje (agregar los
candidatos a `race_control_periods`) o por ratio contra el stint (más simple, pero un umbral más
elegido a mano). La medición ya está hecha; falta la decisión.

---

# Cierre del bloque 1

Lo medido al cerrar el bloque está en `evidence/s7/p1.md`. Esto sólo corrige o completa puntos de las
secciones de arriba, sin borrarlas.

## Decisiones tomadas

| | Decisión |
|---|---|
| **D-3** | **El hueco de `SC_RESTART` no se toca.** Queda declarado como límite conocido de 2026. P2 usa el filtro del 107 % ya fijado (criterio P2-8) y el contraste de 2026 en P4 va a excluir las carreras con arranque detrás del auto de seguridad. Para P1 el impacto medido es nulo (§C-6). |
| **D-7** | **Las dos paradas de Zandvoort 2025 con incidente se conservan y se declaran.** Sin regla de exclusión: la propuesta de `incident_suspected` de §B-4 **no se aplica**. Son datos válidos de un hecho real; el intervalo de ese circuito (16,6–49,1) ya avisa que la cifra no se sostiene. |
| **Tarea `analysis`** | Aprobada, entre `gold` y `quality`. **Se implementa después de validar P2**, no en este bloque. |

## Correcciones a los criterios de P4

- **P4-2b, recuento hecho.** [MEDIDO] La muestra usable de 2024-2025 por **instante de entrada** es de
  **186 paradas bajo auto de seguridad y 39 bajo virtual**, no 197 y 69. El detalle del recuento y las
  39 paradas que entraron en verde están en `p1.md` §7.
- **Los 69 de «bajo virtual» de la sección 3 tenían doble conteo.** [MEDIDO] 13 paradas tuvieron los
  dos regímenes dentro de la ventana y se contaron en las dos columnas; con régimen único son 56.
  **Las cifras de la sección 3 que usan 69 hay que leerlas con esa corrección.** La de P4-3 (30 o más
  paradas usables por régimen) **sigue cumpliéndose** con 186 y 39, aunque el virtual queda al filo.
- **P4-9, Lusail.** Los «63 de 197» se midieron con el criterio viejo y hay que recontarlos sobre las
  186. La regla —publicar también el resultado sin Lusail— no cambia.

## Singapore, explicado

El **−7,10 s de Singapore** de la sección 1, que el paso 0 dejó como hipótesis sin verificar, **quedó
explicado**: en 2025 la FIA subió el límite de velocidad del carril de boxes de 60 a 80 km/h en
Singapur y en Zandvoort. Está contrastado con `lane_duration` en `p1.md` §3.1. Consecuencia: **en esos
dos circuitos, P4 y P5 no mezclan años.**

## Verificación del despliegue (30/12/2026)

El bloque 1 se mergeó a `main`, se desplegó desde GitHub Actions con la aprobación manual del
environment `databricks-deploy`, y el job corrió una vez.

| Qué | Esperado | **Medido** |
|---|---|---|
| Workflow `deploy` | verde | **`plan` success y `deploy` success** |
| SQL de Gold en el workspace | el de `main` | **sha256 idéntico** en `04_fct_pit_loss.sql`, `07_agg_degradation.sql` y `src/pitwall/p1.py` |
| Corrida del job | SUCCESS | **`TERMINATED SUCCESS`**, 4 min 37 s |
| Paradas 2024-2025 | 1 646 | **1 646** |
| Muestra principal 2024-2025 | 1 014 | **1 014** |
| Mediana de la muestra principal | 22,61 s | **22,6095 s** |
| Columnas nuevas | 5 presentes | **las 5**: `window_safety_car`, `window_virtual_safety_car`, `window_sc_restart`, `neutralization_window`, `neutralization_at_entry` |
| `quality` | sin errores | **204 controles, 0 errores, 5 advertencias** |

La tabla cruzada de ventana contra entrada da **exactamente lo mismo** que la comparación hecha con
`SELECT` antes de desplegar (1 183 / 51 / 1 / 15 / 324 / 1 / 24 / 47), y el control
`gold_sin_caida_de_filas` da 2 586 contra un mínimo de 2 586.

**Las 5 advertencias son las de siempre y ninguna es nueva:** `DQ-03_lap_duration_plausible` (384, el
valor conocido desde que entró 2026), `DQ-04_compound_conocido` (3), `DQ-05_rango_de_vueltas_no_vacio`
(31), `DQ-05_stints_sin_solapamiento` (1) y 2 filas de `race_control` en cuarentena por DQ-02.
Ninguna tiene que ver con las columnas nuevas.

---

# Criterios del bloque 3 (P4 y P5)

Escritos el 31/12/2026, **después de haber visto P1 y P2 completos** y **antes de calcular ningún
resultado de P4 ni de P5**. No son ciegos: la pendiente común de P5-R1 existe *porque* P2 mostró que
las tres pendientes por compuesto se pisan, y la regla del instante de entrada (P4-2b) viene del
bloque 1. Lo que sí se fija acá es todo lo que podría acomodarse al resultado: umbrales, mínimos,
estadísticos y reglas de decisión. El resultado se informa **aunque no los cumpla**.

## P5-R · Tasa de desgaste

| # | Criterio |
|---|---|
| **P5-R1** | **Variante posterior al resultado de P2.** Se vuelve a estimar **cada carrera seca de 2024-2025** con el modelo de P2 (efecto fijo de piloto, número de vuelta, nivel propio de cada compuesto, filtro del 107 %, errores agrupados por piloto, los mismos mínimos de P2-1) pero con **una sola pendiente de edad, común a los compuestos**. Cada compuesto conserva su nivel (constante); **no se promedian las tres pendientes de P2**. En todo informe se rotula «variante posterior al resultado de P2». |
| **P5-R2** | **¿Cuánto de la dispersión entre carreras es real?** Con las pendientes `b_i` y sus errores estándar `se_i`: `τ² = máx(0, var(b) − media(se²))` (método de momentos). Se informa `var(b)`, `media(se²)`, `τ`, y la **fracción real `τ²/var(b)`**, con intervalo del 95 % remuestreando carreras (2 000 repeticiones, `SEED = 20260730`). No tiene umbral: describe. **Sólo con esto no se dice que «el circuito manda»**: hay una carrera por circuito y año, así que `τ²` mezcla circuito, año, clima y estrategia. |
| **P5-R3** | **Replicabilidad 2024 contra 2025**, sobre los circuitos con **ambas carreras secas y estimadas**. **Replica** si la mediana de las diferencias absolutas entre años es **≤ 0,02 s/vuelta** **y** el Spearman entre las pendientes de 2024 y 2025 es **≥ 0,6**. **Los dos umbrales son nuestros**, no salen de ninguna fuente. Se informan los dos con intervalo del 95 % remuestreando **circuitos**, y al lado el **ruido esperable**: la mediana de `√(se₂₀₂₄² + se₂₀₂₅²)`, para que se vea si 0,02 siquiera es alcanzable. Con **menos de 8 circuitos** el veredicto es «no se puede decir» y se trata como que **no replica**. |
| **P5-R4** | **Qué tasa usa P5.** Si **replica**: la **tasa por circuito** = media de las pendientes de sus carreras secas, con error `√(Σse²)/n` (no incluye variación entre años: límite declarado); un circuito con una sola carrera seca usa esa carrera. Si **no replica**: la **tasa general** = media de las pendientes de todas las carreras, con la **desviación entre carreras** `sd(b)` como incertidumbre (el valor que tendría una carrera cualquiera, no el error de la media). La tasa se muestrea como normal, **sin truncar en cero**: una tasa negativa debe empujar a «no conviene», no esconderse. |

## P4 · Ahorro bajo neutralización (reemplaza el detalle de P4-1b, P4-8 y P4-9; siguen P4-2b, P4-3, P4-5b, P4-6)

| # | Criterio |
|---|---|
| **P4-A** | **Pérdida bajo neutralización.** Población: paradas de 2024-2025 válidas, en carrera seca, sin bandera roja en la ventana, con régimen **por instante de entrada** (`neutralization_at_entry` = `SAFETY_CAR` o `VIRTUAL_SAFETY_CAR`). Para cada parada en la vuelta `L`: **suma de la vuelta de entrada y la de salida** (`L` y `L+1`) del que paró **menos la mediana de esas mismas dos vueltas** (mismo número de vuelta) de los pilotos de la misma carrera que **no pararon en `L` ni en `L+1`**, con duración conocida en las dos. **Mínimo 3 referencias**; si no, la parada no se usa y se cuenta. *Aclaración de lectura:* el pedido decía «quienes no pararon en esa carrera»; tomado al pie de la letra dejaría sin referencia a casi toda la parrilla, porque casi todos paran alguna vez. Se usa «no pararon **en esas dos vueltas**», que es lo que ya contó `p1.md` §7 (112 y 39). |
| **P4-B** | **Ahorro = pérdida en verde de P1 del mismo circuito − pérdida bajo neutralización.** La pérdida en verde es la **mediana agrupada de 2024-2025** de la muestra principal del circuito (la definición de Imola), salvo **Singapore y Zandvoort, que van por año** de la carrera. Se exige que esa cifra de P1 tenga **10 o más paradas**; si no, la carrera sale del ahorro y se cuenta. **Sin plan B con la mediana global.** |
| **P4-C** | **Resumen primero por carrera, después entre carreras.** Por carrera: mediana del ahorro de sus paradas usables (con una sola parada alcanza). Entre carreras: **mediana de los ahorros por carrera**, con intervalo del 95 % remuestreando **carreras** (2 000 repeticiones, `SEED = 20260730`). En cada repetición también se **vuelve a sortear la cifra de P1** de cada circuito remuestreando sus paradas, así el intervalo arrastra la incertidumbre de P1. Se informa la media como segunda cifra. **Auto de seguridad y virtual, siempre separados.** Sensibilidades publicadas: **sin Lusail**, y **sólo carreras con 3 o más paradas usables**. |
| **P4-D** | **P4-3 completo sobre la muestra que efectivamente entra al ahorro** (después de las 3 referencias y de la cifra de P1): **30 paradas, 5 períodos y 3 carreras** por régimen. Un período es la fila de `race_control_periods` que contiene el instante de entrada. **Si un régimen no cumple los tres, no se publica como conclusión**: se muestra como descriptivo con esa etiqueta y **P5 no lo usa**. |
| **P4-E** | **2026, aparte**, mismo método, con la pérdida en verde de P1 **de 2026** del mismo circuito (10 o más paradas, si no la carrera sale) porque es otro reglamento. **Se excluyen las carreras con arranque o relanzamiento detrás del auto de seguridad**: las que tengan en `race_control` `DELAYED START`, `SAFETY CAR LIGHTS ON`, `FORMATION LAP(S) BEHIND SAFETY CAR` o `EXTRA FORMATION LAP` (lista de `paso0.md` §C-6). Se listan. |
| **P4-F** | **Se declara, antes de ver la cifra:** (1) quedan fuera los períodos donde **paró casi toda la parrilla**, porque no hay 3 referencias (Lusail, Montreal); se informa cuántas paradas y qué carreras; (2) **quienes no pararon no son un grupo elegido al azar**: eligieron quedarse afuera, quizás por posición, por estado del neumático o por estrategia, y si eso se relaciona con el ritmo bajo neutralización, el ahorro sale sesgado en una dirección que no se puede medir; (3) los números de vuelta de pilotos distintos no son exactamente el mismo instante; (4) la pérdida en verde de P1 se mide contra el **ritmo propio del piloto** y la pérdida neutralizada contra **otros pilotos**: son dos referencias distintas y el ahorro es una resta de las dos. |

## P5 · Cuándo conviene una parada extra

**Regla.** Con tasa `r` (s por vuelta de edad), edad actual de la goma `a`, vueltas restantes `N` y
pérdida de parar `L`: **una parada extra conviene si `r · a · N > L`.**

**Por qué el coeficiente de vuelta se cancela.** Seguir cuesta `Σ_{k=1..N} [base + c·(v+k) + r·(a+k)]`;
parar cuesta `L + Σ [base + c·(v+k) + r·k]` (goma nueva del mismo compuesto, edad `k`). La
diferencia es `r·Σ(a+k) − r·Σk = r·a·N`. El término `c·(v+k)` depende de **la vuelta de la
carrera**, no de la goma, y es idéntico en las dos opciones: se va. Lo mismo el nivel del compuesto.
Se verifica con un test numérico (P5-1).

| # | Criterio |
|---|---|
| **P5-1** | La cuenta se **verifica con un test**: se simulan las dos opciones lap por lap con un `c` cualquiera y la diferencia tiene que dar `r·a·N` para varios `c`. |
| **P5-2** | **Supuestos declarados:** desgaste **lineal** en la edad; la goma nueva es **del mismo compuesto**; **sin tráfico ni posición en pista** (salir de boxes detrás de otros cuesta más); `L` es constante; la parada extra es la única diferencia entre las dos opciones. |
| **P5-3** | **Reglamento, verificado en los PDF de la FIA** (2024 Issue 4 y 2025 Issue 1, art. 30.5, `l)` en la numeración de 2024 con cambios marcados y `m)` en la de 2025): **salvo que haya usado intermedios o lluvia, todo piloto debe usar al menos dos especificaciones distintas de neumático seco en la carrera**, una de ellas de las obligatorias de carrera; si no, descalificación. **Excepción:** si la carrera se suspende y no se reanuda, no se descalifica y se suman 30 s. **El texto de 2025 que leí es de julio de 2024 y no trae la regla de tres juegos de Monaco 2025**: eso sólo lo sé por prensa. Consecuencia: **la parada obligatoria no se evalúa con esta cuenta**; sólo se informa **cuánto se ahorra haciéndola bajo neutralización** (el ahorro de P4). La regla `r·a·N > L` se aplica **sólo a quien ya cumplió** con los dos compuestos. Monaco 2025 queda fuera del contraste. |
| **P5-4** | **Propagación.** 4 000 sorteos independientes de `r` (P5-R4), de la pérdida en verde `L_v` (remuestreo de P1) y del ahorro `s` (los de P4-C). Bajo neutralización `L = L_v − s`. Diferencia `d = r·a·N − L`. Veredicto: **«conviene»** si el percentil 2,5 de `d` es > 0, **«no conviene»** si el 97,5 es < 0, **«no se puede decidir»** si el intervalo del 95 % cruza el cero. |
| **P5-5** | **No se extrapola.** Sólo se evalúan los casos con `a + N` ≤ el **percentil 95 de las edades de goma observadas** (vueltas limpias secas de 2024-2025): las de **ese circuito** en modo por circuito, las de **todos** en modo general. Fuera de eso: «fuera de rango», que no se cuenta como decidido ni como indeciso. |
| **P5-6** | **Salida.** Para edades de goma **10, 20 y 30**: la **vuelta de equilibrio `N* = L/(r·a)`** con intervalo, y el menor `N` que da «conviene» y el mayor que da «no conviene», **en verde y bajo cada régimen publicado**. Por circuito **sólo si la tasa replica**. **Porcentaje de «no se puede decidir»** sobre la grilla `a ∈ {10, 20, 30}`, `N ∈ 1..60`, sólo casos en rango, por régimen. |
| **P5-7** | **Contraste descriptivo** en las neutralizaciones de 2024-2025 (auto de seguridad y virtual, carreras secas, sin roja; Monaco 2025 fuera). Pilotos en pista al inicio del período que **ya habían usado dos compuestos secos distintos** (contando la goma puesta). `a` = edad de la goma al inicio del período, `N` = vueltas que faltan. Se cruza el veredicto de la regla con **si el piloto paró durante el período**. **Que coincidan no prueba que la regla sea correcta, ni que no coincidan que sea incorrecta**: la regla ignora tráfico, posición y lo que sabía el equipo. |
