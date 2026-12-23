# Verificación de Gold (S5)

Generado por `exploration/s5_verify.py`. Todos los chequeos pasaron.

## 1. Recálculo completo dos veces (RNF-01, CA-06)

| tabla | filas_1 | filas_2 | hash_igual |
|---|---|---|---|
| model_params | 7 | 7 | True |
| dim_circuit | 24 | 24 | True |
| race_control_periods | 58 | 58 | True |
| fct_clean_laps | 45886 | 45886 | True |
| fct_pit_loss | 1646 | 1646 | True |
| agg_pit_loss | 24 | 24 | True |
| pit_loss_coverage | 48 | 48 | True |
| agg_degradation | 112 | 112 | True |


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

| check | gold | referencia | ok |
|---|---|---|---|
| fct_pit_loss tiene una fila por fila de pit_stops de carrera | 1646 | 1646 | True |
| pit_loss_coverage tiene una fila por carrera | 48 | 48 | True |
| dim_circuit suma las carreras | 48 | 48 | True |
| agg_pit_loss suma las paradas | 1646 | 1646 | True |
| agg_pit_loss suma las paradas de la cifra principal | 971 | 971 | True |
| pit_loss_coverage suma las filas de pit | 1646 | 1646 | True |
| pit_loss_s tiene valor exactamente cuando no hay motivo de exclusión | 1536 | 1536 | True |
| toda parada de la cifra principal tiene pérdida | 0 | 0 | True |
| agg_degradation suma las vueltas lisas de carreras secas | 39701 | 39701 | True |
| toda vuelta limpia existe en Silver con la misma duración | 45886 | 45886 | True |
| períodos SAFETY_CAR = mensajes SAFETY CAR DEPLOYED de carrera | 30 | 30 | True |
| períodos VIRTUAL_SAFETY_CAR = mensajes VIRTUAL SAFETY CAR DEPLOYED de carrera | 22 | 22 | True |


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
| 1646 | 1536 | 363 | 178 | 124 | 46 | 4 | 971 | 22.6 | 10.84 | 108.79 |


## 6. Pendiente agrupada contra pendiente dentro del stint (ADR-005)

| compound | agrupada | dentro_del_stint_mediana_celdas | dentro_del_stint_mediana_confiables | celdas | celdas_confiables |
|---|---|---|---|---|---|
| HARD | -0.1118 | -0.0121 | -0.0121 | 40 | 36 |
| MEDIUM | -0.1522 | 0.0024 | 0.0024 | 39 | 39 |
| SOFT | -0.0656 | 0.0149 | 0.0229 | 33 | 10 |


## 7. Exportado a `evidence/s5/gold/`

- model_params.csv (7 filas)
- dim_circuit.csv (24 filas)
- race_control_periods.csv (58 filas)
- agg_pit_loss.csv (24 filas)
- pit_loss_coverage.csv (48 filas)
- agg_degradation.csv (112 filas)
