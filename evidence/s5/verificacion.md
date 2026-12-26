# Verificación de Gold (S5)

Generado por `exploration/s5_verify.py`. Todos los chequeos pasaron.

## 1. Recálculo completo dos veces (RNF-01, CA-06)

| tabla | filas_1 | filas_2 | hash_igual |
|---|---|---|---|
| model_params | 9 | 9 | True |
| dim_circuit | 24 | 24 | True |
| race_control_periods | 58 | 58 | True |
| fct_clean_laps | 45886 | 45886 | True |
| fct_pit_loss | 1646 | 1646 | True |
| agg_pit_loss | 24 | 24 | True |
| pit_loss_coverage | 48 | 48 | True |
| agg_degradation | 117 | 117 | True |


## 2. Claves

| tabla | clave | repetidas | nulas |
|---|---|---|---|
| model_params | name | 0 | 0 |
| dim_circuit | circuit_key | 0 | 0 |
| race_control_periods | session_key, period_type, start_ts | 0 | 0 |
| fct_clean_laps | session_key, driver_number, lap_number | 0 | 0 |
| fct_pit_loss | session_key, driver_number, lap_number | 0 | 0 |
| agg_pit_loss | circuit_key | 0 | 0 |
| pit_loss_coverage | session_key | 0 | 0 |
| agg_degradation | compound, circuit_key, season | 0 | 0 |


## 3. Coherencia con Silver y entre tablas

| check | tipo | gold | referencia | ok |
|---|---|---|---|---|
| fct_pit_loss tiene una fila por fila de pit_stops de carrera | independiente | 1646 | 1646 | True |
| pit_loss_coverage tiene una fila por carrera | independiente | 48 | 48 | True |
| dim_circuit suma las carreras | independiente | 48 | 48 | True |
| agg_pit_loss suma las paradas | construccion | 1646 | 1646 | True |
| agg_pit_loss suma las paradas de la cifra principal | construccion | 1014 | 1014 | True |
| pit_loss_coverage suma las filas de pit | construccion | 1646 | 1646 | True |
| pit_loss_s tiene valor exactamente cuando no hay motivo de exclusión | construccion | 1536 | 1536 | True |
| toda parada de la cifra principal tiene pérdida | construccion | 0 | 0 | True |
| agg_degradation suma las vueltas lisas de carreras secas | construccion | 41372 | 41372 | True |
| toda vuelta limpia existe en Silver con la misma duración | construccion | 45886 | 45886 | True |
| períodos SAFETY_CAR = mensajes SAFETY CAR DEPLOYED de carrera | independiente | 30 | 30 | True |
| períodos VIRTUAL_SAFETY_CAR = mensajes VIRTUAL SAFETY CAR DEPLOYED de carrera | independiente | 22 | 22 | True |


## 4. Vueltas

| vuelta_1 | sin_date_start | duracion_fuera | salida_de_boxes |
|---|---|---|---|
| 956 | 0 | 120 | 1605 |

Vueltas en Silver (carreras): 52894; limpias: 45886; excluidas: 7008. El resto de las excluidas es neutralización, relanzamiento, entrada a boxes o vuelta sin un stint que la cubra.


## 5. Paradas

| motivo | paradas |
|---|---|
| valida | 1536 |
| bandera_roja | 52 |
| referencia_insuficiente | 50 |
| sin_vuelta_de_salida | 4 |
| sin_duracion_de_entrada | 2 |
| sin_duracion_de_salida | 2 |


Muestra principal y por qué paradas válidas quedaron fuera de ella:

| n_total | n_validas | neutralizadas | carrera_mojada | consecutivas | sin_cambio_de_stint | carril_mayor_60s | cifra_principal | mediana_s | min_s | max_s |
|---|---|---|---|---|---|---|---|---|---|---|
| 1646 | 1536 | 363 | 133 | 124 | 46 | 4 | 1014 | 22.61 | 10.84 | 108.79 |


Sensibilidad de la línea base: restar la mediana de cada stint por separado (entrada + salida - antes - después) en vez de dos veces la mediana de los dos juntos:

| paradas | mediana_actual_s | mediana_alternativa_s | dif_mediana_por_parada_s | dif_p95_por_parada_s |
|---|---|---|---|---|
| 1007 | 22.6 | 22.67 | 0.52 | 1.78 |


Pasos cuya entrada estimada (`pit.date - lane_duration`) cae fuera de la vuelta L:

| pasos | entrada_fuera_de_L | entrada_fuera_de_L_en_cifra_principal |
|---|---|---|
| 1646 | 45 | 4 |


## 6. Pendiente agrupada contra pendiente dentro del stint (ADR-005)

| compound | agrupada_sin_centrar | dentro_del_stint_todas_las_vueltas | dentro_del_stint_mediana_celdas | dentro_del_stint_mediana_confiables | celdas | celdas_confiables |
|---|---|---|---|---|---|---|
| HARD | -0.1074 | -0.0193 | -0.011 | -0.011 | 42 | 38 |
| MEDIUM | -0.1437 | -0.0179 | 0.004 | 0.004 | 41 | 41 |
| SOFT | -0.0497 | 0.0217 | 0.0151 | 0.0234 | 34 | 11 |


## 7. Exportado a `evidence/s5/gold/`

- model_params.csv (9 filas)
- dim_circuit.csv (24 filas)
- race_control_periods.csv (58 filas)
- agg_pit_loss.csv (24 filas)
- pit_loss_coverage.csv (48 filas)
- agg_degradation.csv (117 filas)
