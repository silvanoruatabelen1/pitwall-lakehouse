# S5, Paso 0: qué hay en `pitwall.silver` antes de escribir Gold

Generado por `python exploration/s5_step0.py` el 23/12/2026 14:06 UTC contra `pitwall.silver` (sólo lectura). Datos: [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0. Carrera = `session_name = 'Race'` y no cancelada.

Carreras en `sessions`: 48.

## 1. Paradas y vueltas de salida, por carrera

L = `pit_stops.lap_number`. `L+1 marcada` = existe la vuelta L+1 con `is_pit_out_lap`; `L+1 sin marca` = existe pero no está marcada; `sin L+1` = no hay fila para L+1; `marcada en L` = la propia vuelta L está marcada como salida. Las dos últimas columnas cuentan vueltas de salida sin parada en L-1 (cobertura parcial de `pit`); la vuelta 1 se cuenta aparte porque la salida de la parrilla no es una parada.

| year | circuito | session_key | pilotos | vueltas | vueltas_faltantes | paradas | l1_marcada | l1_sin_marca | sin_l1 | marcada_en_L | sin_vuelta_L | salidas | salidas_v1 | salida_sin_parada |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2024 | Sakhir | 9472 | 20 | 1129 | 0 | 43 | 43 | 0 | 0 | 0 | 0 | 43 | 0 | 0 |
| 2024 | Jeddah | 9480 | 20 | 902 | 0 | 19 | 19 | 0 | 0 | 0 | 0 | 19 | 0 | 0 |
| 2024 | Melbourne | 9488 | 19 | 998 | 0 | 36 | 36 | 0 | 0 | 0 | 0 | 36 | 0 | 0 |
| 2024 | Suzuka | 9496 | 20 | 908 | 0 | 54 | 54 | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| 2024 | Shanghai | 9673 | 20 | 1033 | 0 | 40 | 40 | 0 | 0 | 0 | 0 | 40 | 0 | 0 |
| 2024 | Miami | 9507 | 20 | 1112 | 0 | 28 | 28 | 0 | 0 | 0 | 0 | 28 | 0 | 0 |
| 2024 | Imola | 9515 | 20 | 1239 | 0 | 27 | 27 | 0 | 0 | 1 | 0 | 27 | 0 | 0 |
| 2024 | Monte Carlo | 9523 | 20 | 1237 | 0 | 23 | 23 | 0 | 0 | 0 | 0 | 23 | 0 | 0 |
| 2024 | Montreal | 9531 | 20 | 1272 | 0 | 42 | 42 | 0 | 0 | 0 | 0 | 62 | 20 | 0 |
| 2024 | Catalunya | 9539 | 20 | 1310 | 0 | 42 | 42 | 0 | 0 | 0 | 0 | 42 | 0 | 0 |
| 2024 | Spielberg | 9550 | 20 | 1407 | 0 | 45 | 45 | 0 | 0 | 0 | 0 | 45 | 0 | 0 |
| 2024 | Silverstone | 9558 | 20 | 962 | 0 | 45 | 45 | 0 | 0 | 0 | 0 | 45 | 0 | 0 |
| 2024 | Hungaroring | 9566 | 20 | 1356 | 0 | 40 | 40 | 0 | 0 | 0 | 0 | 40 | 0 | 0 |
| 2024 | Spa-Francorchamps | 9574 | 20 | 842 | 0 | 34 | 34 | 0 | 0 | 0 | 0 | 34 | 0 | 0 |
| 2024 | Zandvoort | 9582 | 20 | 1426 | 0 | 26 | 26 | 0 | 0 | 0 | 0 | 26 | 0 | 0 |
| 2024 | Monza | 9590 | 20 | 1009 | 0 | 30 | 30 | 0 | 0 | 0 | 0 | 30 | 0 | 0 |
| 2024 | Baku | 9598 | 20 | 975 | 0 | 22 | 22 | 0 | 0 | 0 | 0 | 22 | 0 | 0 |
| 2024 | Singapore | 9606 | 20 | 1179 | 0 | 23 | 23 | 0 | 0 | 0 | 0 | 23 | 0 | 0 |
| 2024 | Austin | 9617 | 20 | 1059 | 0 | 23 | 23 | 0 | 0 | 0 | 0 | 23 | 0 | 0 |
| 2024 | Mexico City | 9625 | 20 | 1216 | 0 | 21 | 21 | 0 | 0 | 0 | 0 | 21 | 0 | 0 |
| 2024 | Interlagos | 9636 | 19 | 1137 | 0 | 35 | 35 | 0 | 0 | 2 | 0 | 35 | 0 | 0 |
| 2024 | Las Vegas | 9644 | 20 | 940 | 0 | 39 | 39 | 0 | 0 | 1 | 0 | 39 | 0 | 0 |
| 2024 | Lusail | 9655 | 20 | 944 | 0 | 60 | 60 | 0 | 0 | 29 | 0 | 60 | 0 | 0 |
| 2024 | Yas Marina Circuit | 9662 | 20 | 1037 | 0 | 28 | 28 | 0 | 0 | 2 | 0 | 28 | 0 | 0 |
| 2025 | Melbourne | 9693 | 20 | 928 | 0 | 82 | 82 | 0 | 0 | 34 | 0 | 82 | 0 | 0 |
| 2025 | Shanghai | 9998 | 20 | 1066 | 0 | 25 | 25 | 0 | 0 | 0 | 0 | 25 | 0 | 0 |
| 2025 | Suzuka | 10006 | 20 | 1059 | 0 | 21 | 21 | 0 | 0 | 0 | 0 | 21 | 0 | 0 |
| 2025 | Sakhir | 10014 | 20 | 1129 | 0 | 42 | 42 | 0 | 0 | 0 | 0 | 42 | 0 | 0 |
| 2025 | Jeddah | 10022 | 20 | 899 | 0 | 19 | 19 | 0 | 0 | 0 | 0 | 19 | 0 | 0 |
| 2025 | Miami | 10033 | 19 | 559 | 446 | 18 | 14 | 0 | 4 | 0 | 6 | 14 | 0 | 0 |
| 2025 | Imola | 9987 | 20 | 1207 | 0 | 37 | 37 | 0 | 0 | 0 | 0 | 37 | 0 | 0 |
| 2025 | Monte Carlo | 9979 | 20 | 1425 | 0 | 40 | 40 | 0 | 0 | 0 | 0 | 40 | 0 | 0 |
| 2025 | Catalunya | 9971 | 19 | 1204 | 0 | 54 | 54 | 0 | 0 | 0 | 0 | 54 | 0 | 0 |
| 2025 | Montreal | 9963 | 20 | 1349 | 0 | 82 | 82 | 0 | 0 | 36 | 0 | 82 | 0 | 0 |
| 2025 | Spielberg | 9955 | 20 | 1128 | 0 | 32 | 32 | 0 | 0 | 0 | 0 | 32 | 0 | 0 |
| 2025 | Silverstone | 9947 | 20 | 827 | 0 | 35 | 35 | 0 | 0 | 0 | 0 | 35 | 0 | 0 |
| 2025 | Spa-Francorchamps | 9939 | 20 | 879 | 0 | 26 | 26 | 0 | 0 | 0 | 0 | 26 | 0 | 0 |
| 2025 | Hungaroring | 9928 | 20 | 1369 | 0 | 29 | 29 | 0 | 0 | 0 | 0 | 29 | 0 | 0 |
| 2025 | Zandvoort | 9920 | 20 | 1365 | 0 | 40 | 40 | 0 | 0 | 0 | 0 | 40 | 0 | 0 |
| 2025 | Monza | 9912 | 20 | 976 | 0 | 19 | 19 | 0 | 0 | 0 | 0 | 19 | 0 | 0 |
| 2025 | Baku | 9904 | 20 | 968 | 0 | 21 | 21 | 0 | 0 | 1 | 0 | 21 | 0 | 0 |
| 2025 | Singapore | 9896 | 20 | 1229 | 0 | 23 | 23 | 0 | 0 | 0 | 0 | 23 | 0 | 0 |
| 2025 | Austin | 9888 | 20 | 1067 | 0 | 21 | 21 | 0 | 0 | 0 | 0 | 21 | 0 | 0 |
| 2025 | Mexico City | 9877 | 20 | 1266 | 0 | 27 | 27 | 0 | 0 | 0 | 0 | 27 | 0 | 0 |
| 2025 | Interlagos | 9869 | 20 | 1252 | 0 | 37 | 37 | 0 | 0 | 0 | 0 | 37 | 0 | 0 |
| 2025 | Las Vegas | 9858 | 20 | 888 | 0 | 23 | 23 | 0 | 0 | 1 | 0 | 23 | 0 | 0 |
| 2025 | Lusail | 9850 | 20 | 1070 | 0 | 41 | 41 | 0 | 0 | 1 | 0 | 41 | 0 | 0 |
| 2025 | Yas Marina Circuit | 9839 | 20 | 1156 | 0 | 27 | 27 | 0 | 0 | 0 | 0 | 27 | 0 | 0 |

`vueltas_faltantes`: huecos en `lap_number` por piloto (máximo menos filas).

Totales: {'paradas': 1646, 'l1_marcada': 1642, 'l1_sin_marca': 0, 'sin_l1': 4, 'marcada_en_L': 108, 'salida_sin_parada': 0, 'salidas_v1': 20}. Carreras: 48.

Carreras sin ninguna fila en `pit_stops`: ninguna.

### Contraste de `pit.date` con la ventana de la vuelta L

`desde_inicio_L` = pit.date menos `date_start` de L (s). `fin_L` = `lap_duration` de L o, si es nula, el `date_start` de L+1 menos el de L. Clase: antes de L / dentro de L / después del fin de L. `resto` = pit.date menos fin de L (s): negativo si cae antes de que termine la vuelta.

| clase | paradas | resto_min | resto_p05 | resto_p50 | resto_p95 | resto_max |
|---|---|---|---|---|---|---|
| 0 sin vuelta L | 6 | NULL | NULL | NULL | NULL | NULL |
| 4 dentro de L | 19 | -124.6 | -124.6 | -120.1 | -0.3 | -0.3 |
| 5 después del fin de L | 1621 | 0.4 | 1.4 | 20.2 | 28.6 | 1418.3 |

### Entrada estimada: `pit.date - lane_duration`

La tabla anterior muestra que `pit.date` no es la entrada: cae casi siempre después del fin de L. Si fuera el instante de salida del carril, la entrada sería `pit.date - lane_duration`. Se compara con el inicio de L+1 (sólo paradas de 60 s o menos con `date_start` en L y L+1). `antes_de_L1` = segundos entre esa entrada y el inicio de L+1.

| clase | paradas | antes_de_L1_p05 | antes_de_L1_p50 | antes_de_L1_p95 |
|---|---|---|---|---|
| 2 dentro de L | 1580 | 1.0 | 3.2 | 22.9 |
| 3 en L+1 o después | 5 | -278.2 | -9.3 | -0.4 |

Paradas cuya fecha cae antes del inicio de L o después del inicio de L+1 (hasta 25):

| session_key | driver_number | L | pit_date | inicio_L | dur_L | inicio_L1 | lane_duration |
|---|---|---|---|---|---|---|---|
| 9472 | 27 | 1 | 2024-03-02T15:06:11.115Z | 2024-03-02T15:03:42.341Z | 113.929 | 2024-03-02T15:05:36.269Z | 36.6 |
| 9472 | 24 | 9 | 2024-03-02T15:19:05.235Z | 2024-03-02T15:16:59.925Z | 101.849 | 2024-03-02T15:18:41.933Z | 25.2 |
| 9472 | 18 | 9 | 2024-03-02T15:19:07.623Z | 2024-03-02T15:17:02.856Z | 102.112 | 2024-03-02T15:18:45.037Z | 24.4 |
| 9472 | 31 | 10 | 2024-03-02T15:20:46.058Z | 2024-03-02T15:18:41.340Z | 101.642 | 2024-03-02T15:20:22.824Z | 24.8 |
| 9472 | 2 | 10 | 2024-03-02T15:21:55.789Z | 2024-03-02T15:18:39.989Z | 161.86 | 2024-03-02T15:21:21.935Z | 35.7 |
| 9472 | 63 | 11 | 2024-03-02T15:22:03.605Z | 2024-03-02T15:20:00.058Z | 100.515 | 2024-03-02T15:21:40.623Z | 24.7 |
| 9472 | 16 | 11 | 2024-03-02T15:22:06.457Z | 2024-03-02T15:20:02.545Z | 101.737 | 2024-03-02T15:21:44.282Z | 24.0 |
| 9472 | 20 | 11 | 2024-03-02T15:22:22.107Z | 2024-03-02T15:20:16.971Z | 101.088 | 2024-03-02T15:21:57.941Z | 25.9 |
| 9472 | 11 | 12 | 2024-03-02T15:23:41.972Z | 2024-03-02T15:21:38.999Z | 100.277 | 2024-03-02T15:23:19.588Z | 24.5 |
| 9472 | 81 | 12 | 2024-03-02T15:23:50.520Z | 2024-03-02T15:21:46.243Z | 100.739 | 2024-03-02T15:23:26.832Z | 25.4 |
| 9472 | 44 | 12 | 2024-03-02T15:23:52.389Z | 2024-03-02T15:21:48.265Z | 100.889 | 2024-03-02T15:23:29.125Z | 25.0 |
| 9472 | 10 | 12 | 2024-03-02T15:24:09.090Z | 2024-03-02T15:21:59.507Z | 101.456 | 2024-03-02T15:23:41.046Z | 29.9 |
| 9472 | 77 | 12 | 2024-03-02T15:24:09.531Z | 2024-03-02T15:22:01.819Z | 103.145 | 2024-03-02T15:23:44.914Z | 26.4 |
| 9472 | 4 | 13 | 2024-03-02T15:25:25.101Z | 2024-03-02T15:23:22.125Z | 100.635 | 2024-03-02T15:25:02.671Z | 24.2 |
| 9472 | 3 | 13 | 2024-03-02T15:25:42.894Z | 2024-03-02T15:23:37.402Z | 102.173 | 2024-03-02T15:25:19.740Z | 24.9 |
| 9472 | 55 | 14 | 2024-03-02T15:26:57.817Z | 2024-03-02T15:24:55.375Z | 99.753 | 2024-03-02T15:26:35.190Z | 24.4 |
| 9472 | 22 | 14 | 2024-03-02T15:27:13.176Z | 2024-03-02T15:25:09.093Z | 101.138 | 2024-03-02T15:26:50.268Z | 24.7 |
| 9472 | 14 | 15 | 2024-03-02T15:28:49.395Z | 2024-03-02T15:26:45.326Z | 101.101 | 2024-03-02T15:28:26.320Z | 24.7 |
| 9472 | 23 | 15 | 2024-03-02T15:28:54.348Z | 2024-03-02T15:26:50.290Z | 101.171 | 2024-03-02T15:28:31.478Z | 24.6 |
| 9472 | 1 | 17 | 2024-03-02T15:31:37.825Z | 2024-03-02T15:29:34.687Z | 99.896 | 2024-03-02T15:31:14.461Z | 25.0 |
| 9472 | 27 | 20 | 2024-03-02T15:37:33.888Z | 2024-03-02T15:35:30.115Z | 100.798 | 2024-03-02T15:37:10.892Z | 24.7 |
| 9472 | 18 | 27 | 2024-03-02T15:48:50.340Z | 2024-03-02T15:46:46.827Z | 100.71 | 2024-03-02T15:48:27.503Z | 24.5 |
| 9472 | 24 | 28 | 2024-03-02T15:50:25.427Z | 2024-03-02T15:48:21.492Z | 100.675 | 2024-03-02T15:50:02.148Z | 25.0 |
| 9472 | 2 | 28 | 2024-03-02T15:51:59.543Z | 2024-03-02T15:49:55.707Z | 100.535 | 2024-03-02T15:51:36.212Z | 25.0 |
| 9472 | 31 | 30 | 2024-03-02T15:53:55.836Z | 2024-03-02T15:51:51.294Z | 101.21 | 2024-03-02T15:53:32.529Z | 25.1 |

## 2. Paradas consecutivas, en la vuelta 1 o en la última, y sin vueltas después

Carreras con alguna de estas situaciones (`seguida_en_L1`: el mismo piloto para en L y en L+1, así que la vuelta de salida de la primera es la de entrada de la segunda; `seguida_en_L2`: para en L+2 y no en L+1).

| year | circuito | session_key | paradas | en_vuelta_1 | en_ultima_de_la_carrera | en_ultima_del_piloto | seguida_en_L1 | seguida_en_L2 |
|---|---|---|---|---|---|---|---|---|
| 2024 | Sakhir | 9472 | 43 | 1 | 0 | 0 | 0 | 0 |
| 2024 | Suzuka | 9496 | 54 | 18 | 0 | 0 | 0 | 0 |
| 2024 | Imola | 9515 | 27 | 0 | 0 | 0 | 1 | 0 |
| 2024 | Monte Carlo | 9523 | 23 | 16 | 0 | 0 | 0 | 0 |
| 2024 | Spielberg | 9550 | 45 | 2 | 0 | 0 | 0 | 0 |
| 2024 | Silverstone | 9558 | 45 | 0 | 0 | 0 | 0 | 1 |
| 2024 | Baku | 9598 | 22 | 1 | 0 | 0 | 0 | 0 |
| 2024 | Interlagos | 9636 | 35 | 0 | 0 | 0 | 2 | 2 |
| 2024 | Las Vegas | 9644 | 39 | 0 | 0 | 0 | 1 | 0 |
| 2024 | Lusail | 9655 | 60 | 2 | 0 | 0 | 29 | 2 |
| 2024 | Yas Marina Circuit | 9662 | 28 | 0 | 0 | 0 | 2 | 0 |
| 2025 | Melbourne | 9693 | 82 | 0 | 0 | 0 | 34 | 0 |
| 2025 | Shanghai | 9998 | 25 | 1 | 0 | 0 | 0 | 0 |
| 2025 | Jeddah | 10022 | 19 | 3 | 0 | 0 | 0 | 0 |
| 2025 | Imola | 9987 | 37 | 1 | 0 | 0 | 0 | 1 |
| 2025 | Monte Carlo | 9979 | 40 | 4 | 0 | 0 | 0 | 1 |
| 2025 | Montreal | 9963 | 82 | 0 | 0 | 0 | 36 | 0 |
| 2025 | Zandvoort | 9920 | 40 | 0 | 0 | 0 | 0 | 1 |
| 2025 | Baku | 9904 | 21 | 2 | 0 | 0 | 1 | 0 |
| 2025 | Las Vegas | 9858 | 23 | 2 | 0 | 0 | 1 | 0 |
| 2025 | Lusail | 9850 | 41 | 0 | 0 | 0 | 1 | 0 |

### Paradas y cambio de stint

`con_cambio`: un stint termina en L y otro empieza en L+1. `sin_cambio`: el mismo stint cubre L y L+1 (paso por el carril sin cambiar de juego: sanción, reparación o paso bajo auto de seguridad).

| caso | paradas |
|---|---|
| con_cambio | 1392 |
| sin_cambio | 255 |

### Paradas consecutivas (L y L+1 del mismo piloto)

| year | circuito | session_key | driver_number | L | lane_L | lane_L1 | L1_marcada | dur_L1 |
|---|---|---|---|---|---|---|---|---|
| 2024 | Imola | 9515 | 23 | 8 | 30.0 | 33.1 | true | 163.048 |
| 2024 | Interlagos | 9636 | 24 | 27 | 25.2 | 27.067 | true | 126.376 |
| 2024 | Interlagos | 9636 | 24 | 31 | 1283.1 | 68.542 | true | 1392.307 |
| 2024 | Las Vegas | 9644 | 31 | 11 | 15.7 | 21.142 | true | 114.887 |
| 2024 | Lusail | 9655 | 1 | 35 | 28.303 | 23.8 | true | 169.155 |
| 2024 | Lusail | 9655 | 1 | 36 | 23.8 | 22.7 | true | 168.652 |
| 2024 | Lusail | 9655 | 4 | 35 | 28.024 | 25.5 | true | 170.429 |
| 2024 | Lusail | 9655 | 4 | 36 | 25.5 | 28.7 | true | 167.29 |
| 2024 | Lusail | 9655 | 10 | 35 | 28.792 | 22.7 | true | 142.16 |
| 2024 | Lusail | 9655 | 10 | 36 | 22.7 | 30.4 | true | 141.304 |
| 2024 | Lusail | 9655 | 11 | 35 | 28.088 | 22.7 | true | 143.642 |
| 2024 | Lusail | 9655 | 11 | 36 | 22.7 | 29.4 | true | 158.29 |
| 2024 | Lusail | 9655 | 14 | 35 | 28.628 | 28.592 | true | 146.362 |
| 2024 | Lusail | 9655 | 14 | 36 | 28.592 | 32.8 | true | 135.542 |
| 2024 | Lusail | 9655 | 16 | 35 | 28.46 | 25.6 | true | 157.723 |
| 2024 | Lusail | 9655 | 16 | 36 | 25.6 | 28.9 | true | 166.965 |
| 2024 | Lusail | 9655 | 20 | 36 | 22.6 | 33.3 | true | 130.074 |
| 2024 | Lusail | 9655 | 22 | 35 | 29.024 | 22.7 | true | 143.242 |
| 2024 | Lusail | 9655 | 22 | 36 | 22.7 | 35.8 | true | 118.996 |
| 2024 | Lusail | 9655 | 23 | 35 | 29.179 | 22.7 | true | 142.739 |
| 2024 | Lusail | 9655 | 23 | 36 | 22.7 | 36.5 | true | 118.603 |
| 2024 | Lusail | 9655 | 24 | 35 | 29.085 | 23.2 | true | 146.39 |
| 2024 | Lusail | 9655 | 24 | 36 | 23.2 | 34.8 | true | 129.664 |
| 2024 | Lusail | 9655 | 27 | 36 | 23.8 | 37.6 | true | 119.627 |
| 2024 | Lusail | 9655 | 30 | 35 | 45.049 | 22.7 | true | 159.436 |
| 2024 | Lusail | 9655 | 30 | 36 | 22.7 | 26.7 | true | 115.739 |
| 2024 | Lusail | 9655 | 44 | 34 | 37.915 | 23.4 | true | 177.756 |
| 2024 | Lusail | 9655 | 44 | 35 | 23.4 | 26.8 | true | 169.975 |
| 2024 | Lusail | 9655 | 55 | 36 | 22.7 | 34.3 | true | 133.402 |
| 2024 | Lusail | 9655 | 63 | 35 | 27.87 | 22.7 | true | 142.188 |
| 2024 | Lusail | 9655 | 63 | 36 | 22.7 | 34.0 | true | 134.784 |
| 2024 | Lusail | 9655 | 77 | 35 | 28.968 | 28.1 | true | 171.06 |
| 2024 | Lusail | 9655 | 81 | 36 | 22.8 | 29.3 | true | 165.54 |
| 2024 | Yas Marina Circuit | 9662 | 20 | 29 | 21.678 | 22.815 | true | 121.98 |
| 2024 | Yas Marina Circuit | 9662 | 30 | 23 | 23.415 | 22.565 | true | 116.467 |
| 2025 | Melbourne | 9693 | 1 | 2 | 13.4 | 13.7 | true | 162.145 |
| 2025 | Melbourne | 9693 | 1 | 3 | 13.7 | 12.9 | true | 155.775 |
| 2025 | Melbourne | 9693 | 4 | 2 | 13.3 | 12.9 | true | 161.723 |
| 2025 | Melbourne | 9693 | 4 | 3 | 12.9 | 12.8 | true | 156.053 |
| 2025 | Melbourne | 9693 | 5 | 2 | 14.4 | 16.3 | true | 165.217 |
| 2025 | Melbourne | 9693 | 5 | 3 | 16.3 | 14.2 | true | 154.822 |
| 2025 | Melbourne | 9693 | 10 | 2 | 15.1 | 15.7 | true | 162.892 |
| 2025 | Melbourne | 9693 | 10 | 3 | 15.7 | 14.7 | true | 154.589 |
| 2025 | Melbourne | 9693 | 12 | 2 | 14.6 | 16.3 | true | 164.755 |
| 2025 | Melbourne | 9693 | 12 | 3 | 16.3 | 13.9 | true | 154.598 |
| 2025 | Melbourne | 9693 | 14 | 2 | 15.5 | 16.2 | true | 163.345 |
| 2025 | Melbourne | 9693 | 14 | 3 | 16.2 | 15.0 | true | 154.706 |
| 2025 | Melbourne | 9693 | 16 | 2 | 14.1 | 14.6 | true | 162.161 |
| 2025 | Melbourne | 9693 | 16 | 3 | 14.6 | 14.1 | true | 155.802 |
| 2025 | Melbourne | 9693 | 18 | 2 | 15.5 | 16.0 | true | 163.938 |
| 2025 | Melbourne | 9693 | 18 | 3 | 16.0 | 14.4 | true | 154.871 |
| 2025 | Melbourne | 9693 | 22 | 2 | 14.9 | 15.2 | true | 162.92 |
| 2025 | Melbourne | 9693 | 22 | 3 | 15.2 | 13.6 | true | 155.195 |
| 2025 | Melbourne | 9693 | 23 | 2 | 15.0 | 16.9 | true | 163.623 |
| 2025 | Melbourne | 9693 | 23 | 3 | 16.9 | 14.2 | true | 154.281 |
| 2025 | Melbourne | 9693 | 27 | 2 | 15.1 | 15.9 | true | 164.223 |
| 2025 | Melbourne | 9693 | 27 | 3 | 15.9 | 14.1 | true | 155.137 |
| 2025 | Melbourne | 9693 | 30 | 2 | 14.7 | 16.3 | true | 165.341 |
| 2025 | Melbourne | 9693 | 30 | 3 | 16.3 | 18.88 | true | 160.393 |
| 2025 | Melbourne | 9693 | 31 | 2 | 14.3 | 16.4 | true | 165.071 |

_(48 filas más no mostradas)_

### Paradas en la vuelta 1

| year | circuito | session_key | driver_number | L | lane_duration | L1_marcada |
|---|---|---|---|---|---|---|
| 2024 | Sakhir | 9472 | 27 | 1 | 36.6 | true |
| 2024 | Suzuka | 9496 | 1 | 1 | 1575.6 | true |
| 2024 | Suzuka | 9496 | 2 | 1 | 1585.2 | true |
| 2024 | Suzuka | 9496 | 4 | 1 | 1580.1 | true |
| 2024 | Suzuka | 9496 | 10 | 1 | 1586.7 | true |
| 2024 | Suzuka | 9496 | 11 | 1 | 1577.6 | true |
| 2024 | Suzuka | 9496 | 14 | 1 | 1580.9 | true |
| 2024 | Suzuka | 9496 | 16 | 1 | 1583.3 | true |
| 2024 | Suzuka | 9496 | 18 | 1 | 1585.9 | true |
| 2024 | Suzuka | 9496 | 20 | 1 | 1584.6 | true |
| 2024 | Suzuka | 9496 | 22 | 1 | 1584.5 | true |
| 2024 | Suzuka | 9496 | 24 | 1 | 1582.9 | true |
| 2024 | Suzuka | 9496 | 27 | 1 | 1580.8 | true |
| 2024 | Suzuka | 9496 | 31 | 1 | 1586.0 | true |
| 2024 | Suzuka | 9496 | 44 | 1 | 1580.6 | true |
| 2024 | Suzuka | 9496 | 55 | 1 | 1580.0 | true |
| 2024 | Suzuka | 9496 | 63 | 1 | 1581.2 | true |
| 2024 | Suzuka | 9496 | 77 | 1 | 1582.5 | true |
| 2024 | Suzuka | 9496 | 81 | 1 | 1580.2 | true |
| 2024 | Monte Carlo | 9523 | 1 | 1 | 2372.6 | true |
| 2024 | Monte Carlo | 9523 | 2 | 1 | 2391.6 | true |
| 2024 | Monte Carlo | 9523 | 3 | 1 | 2385.8 | true |
| 2024 | Monte Carlo | 9523 | 4 | 1 | 2365.5 | true |
| 2024 | Monte Carlo | 9523 | 10 | 1 | 2381.8 | true |
| 2024 | Monte Carlo | 9523 | 14 | 1 | 2389.4 | true |
| 2024 | Monte Carlo | 9523 | 16 | 1 | 2358.0 | true |
| 2024 | Monte Carlo | 9523 | 18 | 1 | 2383.5 | true |
| 2024 | Monte Carlo | 9523 | 22 | 1 | 2377.5 | true |
| 2024 | Monte Carlo | 9523 | 23 | 1 | 2381.3 | true |
| 2024 | Monte Carlo | 9523 | 24 | 1 | 2386.4 | true |
| 2024 | Monte Carlo | 9523 | 44 | 1 | 2375.3 | true |
| 2024 | Monte Carlo | 9523 | 55 | 1 | 2327.0 | true |
| 2024 | Monte Carlo | 9523 | 63 | 1 | 2369.3 | true |
| 2024 | Monte Carlo | 9523 | 77 | 1 | 2394.0 | true |
| 2024 | Monte Carlo | 9523 | 81 | 1 | 2357.6 | true |
| 2024 | Spielberg | 9550 | 2 | 1 | 31.7 | true |
| 2024 | Spielberg | 9550 | 16 | 1 | 31.9 | true |
| 2024 | Baku | 9598 | 18 | 1 | 21.1 | true |
| 2024 | Lusail | 9655 | 18 | 1 | 29.783 | true |
| 2024 | Lusail | 9655 | 27 | 1 | 32.957 | true |
| 2025 | Las Vegas | 9858 | 5 | 1 | 33.23 | true |
| 2025 | Las Vegas | 9858 | 22 | 1 | 21.383 | true |
| 2025 | Baku | 9904 | 23 | 1 | 20.758 | true |
| 2025 | Baku | 9904 | 31 | 1 | 20.691 | true |
| 2025 | Monte Carlo | 9979 | 5 | 1 | 37.243 | true |
| 2025 | Monte Carlo | 9979 | 10 | 1 | 24.376 | true |
| 2025 | Monte Carlo | 9979 | 22 | 1 | 24.525 | true |
| 2025 | Monte Carlo | 9979 | 87 | 1 | 50.191 | true |
| 2025 | Imola | 9987 | 31 | 1 | 30.506 | true |
| 2025 | Shanghai | 9998 | 5 | 1 | 23.385 | true |
| 2025 | Jeddah | 10022 | 5 | 1 | 21.854 | true |
| 2025 | Jeddah | 10022 | 7 | 1 | 20.571 | true |
| 2025 | Jeddah | 10022 | 31 | 1 | 21.512 | true |

### Última parada de cada piloto: qué vueltas quedan después

`filas_despues` = filas de `laps` con `lap_number > L`; `validas_despues` = las de esas con `lap_duration` entre 60 y 200 s (DQ-03).

| caso | pilotos_con_parada |
|---|---|
| b) hay filas pero ninguna válida | 2 |
| c) 1 o 2 válidas | 45 |
| d) 3 o más válidas | 866 |

| session_key | driver_number | ultima_parada | filas_despues | validas_despues |
|---|---|---|---|---|
| 9636 | 43 | 30 | 1 | 0 |
| 9920 | 16 | 52 | 1 | 0 |

## 3. race_control

### Mensajes por categoría

| category | mensajes | distintos | sin_flag | sin_vuelta |
|---|---|---|---|---|
| Flag | 2228 | 1243 | 0 | 0 |
| Other | 1826 | 1472 | 1826 | 1 |
| Drs | 129 | 2 | 129 | 0 |
| SessionStatus | 102 | 3 | 102 | 0 |
| SafetyCar | 100 | 5 | 100 | 0 |
| CarEvent | 5 | 5 | 5 | 0 |

### Mensajes distintos de `category = SafetyCar`

| flag | message | veces | carreras |
|---|---|---|---|
| NULL | SAFETY CAR DEPLOYED | 30 | 20 |
| NULL | SAFETY CAR IN THIS LAP | 28 | 19 |
| NULL | SAFETY CAR THROUGH THE PIT LANE | 2 | 2 |
| NULL | VIRTUAL SAFETY CAR DEPLOYED | 22 | 17 |
| NULL | VIRTUAL SAFETY CAR ENDING | 18 | 14 |

### Otras categorías que mencionan safety car, VSC o virtual

Dígitos reemplazados por `#` y siglas de piloto por `(XXX)`.

| category | flag | mensaje | veces |
|---|---|---|---|
| Other | NULL | ALL CARS MAY OVERTAKE THE SAFETY CAR | 2 |
| Other | NULL | ALL CARS TO FOLLOW THE SAFETY CAR THROUGH THE PIT LANE | 1 |
| Other | NULL | FIA STEWARDS: # SECOND TIME PENALTY FOR CAR # (XXX) - SAFETY CAR INFRINGEMENT | 3 |
| Other | NULL | FIA STEWARDS: INCIDENT INVOLVING CAR # (XXX) NO FURTHER ACTION - SAFETY CAR INFRINGEMENT | 4 |
| Other | NULL | FIA STEWARDS: INCIDENT INVOLVING CAR # (XXX) UNDER INVESTIGATION - SAFETY CAR INFRINGEMENT | 6 |
| Other | NULL | FIA STEWARDS: INCIDENT INVOLVING CAR # (XXX) WILL BE INVESTIGATED AFTER THE RACE - ENTERING PIT LANE UNDER SAFETY CAR CONDITIONS | 1 |
| Other | NULL | FIA STEWARDS: INCIDENT INVOLVING CAR # (XXX) WILL BE INVESTIGATED AFTER THE RACE - VIRTUAL SAFETY CAR INFRINGEMENT | 4 |
| Other | NULL | FIA STEWARDS: INCIDENT INVOLVING CARS # (XXX) AND # (XXX) REVIEWED NO FURTHER INVESTIGATION - SAFETY CAR INFRINGEMENT | 1 |
| Other | NULL | FIA STEWARDS: INCIDENT INVOLVING CARS # (XXX) AND # (XXX) UNDER INVESTIGATION - SAFETY CAR INFRINGEMENT | 1 |
| Other | NULL | FIA STEWARDS: INCIDENT INVOLVING CARS # (XXX) AND # (XXX) WILL BE INVESTIGATED AFTER THE RACE - SAFETY CAR INFRINGEMENT | 1 |
| Other | NULL | FIA STEWARDS: INCIDENT INVOLVING CARS # (XXX), # (XXX), # (XXX), # (XXX), # (XXX), # (XXX) AND # (XXX) WILL BE INVESTIGATED AFTER THE RACE - SAFETY CAR INFRINGEMENT | 1 |
| Other | NULL | FIA STEWARDS: PENALTY SERVED - # SECOND TIME PENALTY FOR CAR # (XXX) - SAFETY CAR INFRINGEMENT | 1 |
| Other | NULL | FIA STEWARDS: TURN # INCIDENT INVOLVING CARS # (XXX) AND # (XXX) REVIEWED NO FURTHER INVESTIGATION - SAFETY CAR INFRINGEMENT | 1 |
| Other | NULL | FORMATION LAP WILL BE STARTED BEHIND THE SAFETY CAR | 2 |
| Other | NULL | INCIDENT INVOLVING CAR # (XXX) NOTED - ENTERING PIT LANE UNDER SAFETY CAR CONDITIONS | 1 |
| Other | NULL | INCIDENT INVOLVING CAR # (XXX) NOTED - SAFETY CAR INFRINGEMENT | 6 |
| Other | NULL | INCIDENT INVOLVING CAR # (XXX) NOTED - VIRTUAL SAFETY CAR INFRINGEMENT | 4 |
| Other | NULL | INCIDENT INVOLVING CARS # (XXX) AND # (XXX) NOTED - SAFETY CAR INFRINGEMENT | 3 |
| Other | NULL | INCIDENT INVOLVING CARS # (XXX), # (XXX), # (XXX), # (XXX), # (XXX), # (XXX) AND # (XXX) NOTED - SAFETY CAR INFRINGEMENT | 1 |
| Other | NULL | LAPPED CAR MAY NOW OVERTAKE THE SAFETY CAR: # | 3 |
| Other | NULL | LAPPED CARS MAY NOW OVERTAKE THE SAFETY CAR: # AND # | 1 |
| Other | NULL | LAPPED CARS MAY NOW OVERTAKE THE SAFETY CAR: #, # | 1 |
| Other | NULL | LAPPED CARS MAY NOW OVERTAKE THE SAFETY CAR: #, #, #, # | 1 |
| Other | NULL | LAPPED CARS MAY NOW OVERTAKE THE SAFETY CAR: #, #, #, #, #, #, #, # | 1 |
| Other | NULL | RACE WILL START BEHIND THE SAFETY CAR | 1 |
| Other | NULL | SAFETY CAR WILL USE START/FINISH STRAIGHT | 2 |
| Other | NULL | TURN # INCIDENT INVOLVING CARS # (XXX) AND # (XXX) NOTED - SAFETY CAR INFRINGEMENT | 1 |

### Mensajes de banderas y estado de sesión (los que fijan la bandera roja)

| category | flag | mensaje | veces |
|---|---|---|---|
| Flag | CHEQUERED | CHEQUERED FLAG | 48 |
| Flag | RED | RED FLAG | 4 |
| SessionStatus | NULL | SESSION ABORTED | 3 |
| SessionStatus | NULL | SESSION FINISHED | 48 |
| SessionStatus | NULL | SESSION STARTED | 51 |

### Otros mensajes que anuncian un relanzamiento

| category | mensaje | veces |
|---|---|---|
| Other | ORDER FOR RESTART: #, #, #, #, #, #, #, #, #, #, #, #, #, #, #, # | 1 |
| Other | ORDER FOR RESTART: #, #, #, #, #, #, #, #, #, #, #, #, #, #, #, #, # | 1 |
| Other | ORDER FOR RESTART: #, #, #, #, #, #, #, #, #, #, #, #, #, #, #, #, #, # | 1 |
| Other | RACE WILL RESUME AT #:# | 4 |
| Other | RACE WILL RESUME AT #:# - ROLLING START PROCEDURE | 2 |
| Other | RACE WILL RESUME AT #:# - STANDING START PROCEDURE | 2 |
| Other | ROLLING START | 2 |
| Other | STARTING PROCEDURE SUSPENDED | 1 |

### Mensajes de arranque y relanzamiento detrás del auto de seguridad, por carrera

| year | circuito | session_key | date | lap_number | category | message |
|---|---|---|---|---|---|---|
| 2024 | Suzuka | 9496 | 2024-04-07T05:20:23.000Z | 2 | Other | RACE WILL RESUME AT 14:32 |
| 2024 | Suzuka | 9496 | 2024-04-07T05:30:00.000Z | 2 | Other | RACE WILL RESUME AT 14:32 - STANDING START PROCEDURE |
| 2024 | Suzuka | 9496 | 2024-04-07T05:32:48.000Z | 2 | Other | STANDING START PROCEDURE |
| 2024 | Monte Carlo | 9523 | 2024-05-26T13:29:32.000Z | 1 | Other | RACE WILL RESUME AT 15:44 |
| 2024 | Monte Carlo | 9523 | 2024-05-26T13:42:01.000Z | 1 | Other | RACE WILL RESUME AT 15:44 - STANDING START PROCEDURE |
| 2024 | Monte Carlo | 9523 | 2024-05-26T13:44:53.000Z | 2 | Other | STANDING START |
| 2024 | Interlagos | 9636 | 2024-11-03T15:36:58.000Z | 1 | Other | FORMATION LAP WILL START AT 12:47 |
| 2024 | Interlagos | 9636 | 2024-11-03T16:51:37.000Z | 33 | Other | RACE WILL RESUME AT 14:02 |
| 2024 | Interlagos | 9636 | 2024-11-03T17:00:01.000Z | 33 | Other | RACE WILL RESUME AT 14:06 - ROLLING START PROCEDURE |
| 2024 | Interlagos | 9636 | 2024-11-03T17:00:20.000Z | 33 | Other | RACE WILL RESUME AT 14:02 - ROLLING START PROCEDURE |
| 2024 | Interlagos | 9636 | 2024-11-03T17:02:36.000Z | 33 | Other | ROLLING START |
| 2024 | Lusail | 9655 | 2024-12-01T16:59:01.000Z | 36 | SafetyCar | SAFETY CAR THROUGH THE PIT LANE |
| 2024 | Lusail | 9655 | 2024-12-01T17:03:37.000Z | 38 | Other | SAFETY CAR WILL USE START/FINISH STRAIGHT |
| 2025 | Melbourne | 9693 | 2025-03-16T04:04:15.000Z | 1 | Other | FORMATION LAP WILL START AT 15:15 |
| 2025 | Melbourne | 9693 | 2025-03-16T04:21:22.000Z | 2 | SafetyCar | SAFETY CAR THROUGH THE PIT LANE |
| 2025 | Melbourne | 9693 | 2025-03-16T04:30:00.000Z | 5 | Other | SAFETY CAR WILL USE START/FINISH STRAIGHT |
| 2025 | Spa-Francorchamps | 9939 | 2025-07-27T12:55:01.000Z | 1 | Other | FORMATION LAP WILL BE STARTED BEHIND THE SAFETY CAR |
| 2025 | Spa-Francorchamps | 9939 | 2025-07-27T13:01:44.000Z | 1 | Other | STARTING PROCEDURE SUSPENDED |
| 2025 | Spa-Francorchamps | 9939 | 2025-07-27T14:04:44.000Z | 1 | Other | RACE WILL RESUME AT 16:20 |
| 2025 | Spa-Francorchamps | 9939 | 2025-07-27T14:15:01.000Z | 1 | Other | RACE WILL START BEHIND THE SAFETY CAR |
| 2025 | Spa-Francorchamps | 9939 | 2025-07-27T14:29:35.000Z | 4 | Other | ROLLING START |
| 2025 | Silverstone | 9947 | 2025-07-06T13:55:00.000Z | 1 | Other | FORMATION LAP WILL BE STARTED BEHIND THE SAFETY CAR |
| 2025 | Silverstone | 9947 | 2025-07-06T14:00:55.000Z | 1 | Other | STANDING START |
| 2025 | Spielberg | 9955 | 2025-06-29T13:04:23.000Z | 1 | Other | FORMATION LAP WILL START AT 15:15 |
| 2025 | Montreal | 9963 | 2025-06-15T19:27:49.000Z | 67 | Other | ALL CARS TO FOLLOW THE SAFETY CAR THROUGH THE PIT LANE |
| 2025 | Montreal | 9963 | 2025-06-15T19:54:57.000Z | 70 | Other | START/FINISH STRAIGHT INCIDENT INVOLVING CARS 4 (NOR) AND 81 (PIA) NOTED - CAUSING A COLLISION |
| 2025 | Montreal | 9963 | 2025-06-15T19:58:19.000Z | 70 | Other | FIA STEWARDS: START/FINISH STRAIGHT INCIDENT INVOLVING CARS 4 (NOR) AND 81 (PIA) WILL BE INVESTIGATED AFTER THE RACE - CAUSING A COLLISION |
| 2025 | Catalunya | 9971 | 2025-06-01T14:41:03.000Z | 66 | Other | START/FINISH STRAIGHT INCIDENT INVOLVING CARS 1 (VER) AND 16 (LEC) NOTED - CAUSING A COLLISION |
| 2025 | Catalunya | 9971 | 2025-06-01T14:42:18.000Z | 66 | Other | FIA STEWARDS: START/FINISH STRAIGHT INCIDENT INVOLVING CARS 1 (VER) AND 16 (LEC) WILL BE INVESTIGATED AFTER THE RACE - CAUSING A COLLISION |

### Filas con `lap_number` nulo

| mensajes | lap_number_nulo | nulo_en_safetycar |
|---|---|---|
| 4390 | 1 | 0 |

| year | circuito | session_key | category | message | date |
|---|---|---|---|---|---|
| 2024 | Miami | 9507 | Other | PINK HEAD PADDING MATERIAL MUST BE USED | 2024-05-05T19:08:46.000Z |

### Despliegues y cierres por carrera

Con la máquina de estados provisoria: un SC cierra un VSC abierto; roja = desde RED o SESSION ABORTED hasta SESSION STARTED; los períodos abiertos al final se cierran en la bandera a cuadros o en `date_end`.

| año | circuito | session_key | SC_desp | SC_cierre | VSC_desp | VSC_cierre | VSC_cerrado_por_SC | SC_sin_cierre | VSC_sin_cierre | roja_inicios | roja_sin_cierre | anomalías |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2024 | Sakhir | 9472 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Jeddah | 9480 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Melbourne | 9488 | 0 | 0 | 2 | 1 | 0 | 0 | 1 | 0 | 0 |  |
| 2024 | Suzuka | 9496 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 |  |
| 2024 | Shanghai | 9673 | 2 | 2 | 1 | 0 | 1 | 0 | 0 | 0 | 0 |  |
| 2024 | Miami | 9507 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Imola | 9515 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Monte Carlo | 9523 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 |  |
| 2024 | Montreal | 9531 | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Catalunya | 9539 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Spielberg | 9550 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Silverstone | 9558 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Hungaroring | 9566 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Spa-Francorchamps | 9574 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Zandvoort | 9582 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Monza | 9590 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Baku | 9598 | 0 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 |  |
| 2024 | Singapore | 9606 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Austin | 9617 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Mexico City | 9625 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Interlagos | 9636 | 2 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 0 | SC desplegado con SC abierto: 1 |
| 2024 | Las Vegas | 9644 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2024 | Lusail | 9655 | 3 | 3 | 1 | 0 | 1 | 0 | 0 | 0 | 0 |  |
| 2024 | Yas Marina Circuit | 9662 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Melbourne | 9693 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Shanghai | 9998 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Suzuka | 10006 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Sakhir | 10014 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Jeddah | 10022 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Miami | 10033 | 0 | 0 | 3 | 3 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Imola | 9987 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Monte Carlo | 9979 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Catalunya | 9971 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Montreal | 9963 | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |  |
| 2025 | Spielberg | 9955 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Silverstone | 9947 | 2 | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Spa-Francorchamps | 9939 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 |  |
| 2025 | Hungaroring | 9928 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Zandvoort | 9920 | 3 | 3 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Monza | 9912 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Baku | 9904 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Singapore | 9896 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Austin | 9888 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Mexico City | 9877 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Interlagos | 9869 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Las Vegas | 9858 | 0 | 0 | 2 | 2 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Lusail | 9850 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |
| 2025 | Yas Marina Circuit | 9839 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |  |

Totales: {'SC_desp': 30, 'SC_cierre': 28, 'VSC_desp': 22, 'VSC_cierre': 18, 'VSC_cerrado_por_SC': 2, 'SC_sin_cierre': 1, 'VSC_sin_cierre': 2, 'roja_inicios': 4, 'roja_sin_cierre': 0}.

### Secuencias en las carreras con bandera roja o con períodos sin cierre

**2024 Melbourne (9488)**

| fecha | category | flag | message |
|---|---|---|---|
| 2024-03-24T04:03:12.429Z | SessionStatus | NULL | SESSION STARTED |
| 2024-03-24T04:26:24.000Z | SafetyCar | NULL | VIRTUAL SAFETY CAR DEPLOYED |
| 2024-03-24T04:27:29.000Z | SafetyCar | NULL | VIRTUAL SAFETY CAR ENDING |
| 2024-03-24T05:22:02.000Z | SafetyCar | NULL | VIRTUAL SAFETY CAR DEPLOYED |
| 2024-03-24T05:23:37.000Z | Flag | CHEQUERED | CHEQUERED FLAG |
| 2024-03-24T05:23:39.459Z | SessionStatus | NULL | SESSION FINISHED |

Períodos: VSC 04:26:24→04:27:29 (mensaje de cierre); VSC 05:22:02→05:23:37 (SIN CIERRE)

**2024 Suzuka (9496)**

| fecha | category | flag | message |
|---|---|---|---|
| 2024-04-07T05:03:42.055Z | SessionStatus | NULL | SESSION STARTED |
| 2024-04-07T05:04:24.000Z | Flag | RED | RED FLAG |
| 2024-04-07T05:04:24.473Z | SessionStatus | NULL | SESSION ABORTED |
| 2024-04-07T05:32:00.407Z | SessionStatus | NULL | SESSION STARTED |
| 2024-04-07T06:58:05.000Z | Flag | CHEQUERED | CHEQUERED FLAG |
| 2024-04-07T06:58:05.821Z | SessionStatus | NULL | SESSION FINISHED |

Períodos: ROJA 05:04:24→05:32:00 (SESSION STARTED)

**2024 Monte Carlo (9523)**

| fecha | category | flag | message |
|---|---|---|---|
| 2024-05-26T13:03:11.068Z | SessionStatus | NULL | SESSION STARTED |
| 2024-05-26T13:04:07.561Z | SessionStatus | NULL | SESSION ABORTED |
| 2024-05-26T13:04:08.000Z | Flag | RED | RED FLAG |
| 2024-05-26T13:44:00.121Z | SessionStatus | NULL | SESSION STARTED |
| 2024-05-26T15:26:26.000Z | Flag | CHEQUERED | CHEQUERED FLAG |
| 2024-05-26T15:26:26.884Z | SessionStatus | NULL | SESSION FINISHED |

Períodos: ROJA 13:04:07→13:44:00 (SESSION STARTED)

**2024 Baku (9598)**

| fecha | category | flag | message |
|---|---|---|---|
| 2024-09-15T11:04:10.844Z | SessionStatus | NULL | SESSION STARTED |
| 2024-09-15T12:34:38.000Z | SafetyCar | NULL | VIRTUAL SAFETY CAR DEPLOYED |
| 2024-09-15T12:37:07.000Z | Flag | CHEQUERED | CHEQUERED FLAG |
| 2024-09-15T12:37:09.072Z | SessionStatus | NULL | SESSION FINISHED |

Períodos: VSC 12:34:38→12:37:07 (SIN CIERRE)

**2024 Interlagos (9636)**

| fecha | category | flag | message |
|---|---|---|---|
| 2024-11-03T15:49:57.515Z | SessionStatus | NULL | SESSION STARTED |
| 2024-11-03T16:28:21.000Z | SafetyCar | NULL | VIRTUAL SAFETY CAR DEPLOYED |
| 2024-11-03T16:29:50.000Z | SafetyCar | NULL | VIRTUAL SAFETY CAR ENDING |
| 2024-11-03T16:32:53.000Z | SafetyCar | NULL | SAFETY CAR DEPLOYED |
| 2024-11-03T16:37:21.752Z | SessionStatus | NULL | SESSION ABORTED |
| 2024-11-03T16:37:22.000Z | Flag | RED | RED FLAG |
| 2024-11-03T17:02:00.390Z | SessionStatus | NULL | SESSION STARTED |
| 2024-11-03T17:13:14.000Z | SafetyCar | NULL | SAFETY CAR DEPLOYED |
| 2024-11-03T17:18:04.000Z | SafetyCar | NULL | SAFETY CAR IN THIS LAP |
| 2024-11-03T17:56:52.000Z | Flag | CHEQUERED | CHEQUERED FLAG |
| 2024-11-03T17:56:52.172Z | SessionStatus | NULL | SESSION FINISHED |

Períodos: VSC 16:28:21→16:29:50 (mensaje de cierre); ROJA 16:37:21→17:02:00 (SESSION STARTED); SC 16:32:53→17:18:04 (mensaje de cierre)

**2025 Montreal (9963)**

| fecha | category | flag | message |
|---|---|---|---|
| 2025-06-15T18:03:04.635Z | SessionStatus | NULL | SESSION STARTED |
| 2025-06-15T19:27:32.000Z | SafetyCar | NULL | SAFETY CAR DEPLOYED |
| 2025-06-15T19:34:56.000Z | Flag | CHEQUERED | CHEQUERED FLAG |
| 2025-06-15T19:34:57.557Z | SessionStatus | NULL | SESSION FINISHED |

Períodos: SC 19:27:32→19:34:56 (SIN CIERRE)

**2025 Spa-Francorchamps (9939)**

| fecha | category | flag | message |
|---|---|---|---|
| 2025-07-27T13:01:58.000Z | Flag | RED | RED FLAG |
| 2025-07-27T14:20:00.065Z | SessionStatus | NULL | SESSION STARTED |
| 2025-07-27T15:45:22.000Z | Flag | CHEQUERED | CHEQUERED FLAG |
| 2025-07-27T15:45:22.827Z | SessionStatus | NULL | SESSION FINISHED |

Períodos: ROJA 13:01:58→14:20:00 (SESSION STARTED)

## 4. lane_duration

Paradas en carreras: 1646. `lane_duration` nula: 0.

| concepto | paradas |
|---|---|
| paradas | 1646 |
| lane > 60 s | 55 |
| entrada dentro de roja | 1 |
| vueltas L o L+1 solapan con roja | 52 |
| entrada bajo SC o VSC | 392 |
| vueltas L o L+1 solapan con SC o VSC | 429 |
| lane > 60 s y entrada dentro de roja | 1 |
| lane > 60 s y vueltas solapan con roja | 51 |
| lane > 60 s, sin roja (ni entrada ni vueltas) | 4 |
| lane > 60 s, sin roja y bajo SC o VSC | 2 |
| roja (vueltas) y lane <= 60 s | 1 |

### Paradas de más de 60 s

| carrera | piloto | L | lane_duration | entrada en roja | vueltas solapan roja | bajo SC o VSC |
|---|---|---|---|---|---|---|
| 2024 Interlagos | 24 | 31 | 1283.1 | True | True | True |
| 2024 Interlagos | 1 | 32 | 1409.3 | False | True | True |
| 2024 Interlagos | 4 | 32 | 1415.3 | False | True | True |
| 2024 Interlagos | 10 | 32 | 1407.5 | False | True | True |
| 2024 Interlagos | 11 | 32 | 1425.2 | False | True | True |
| 2024 Interlagos | 14 | 32 | 1422.8 | False | True | True |
| 2024 Interlagos | 16 | 32 | 1420.2 | False | True | True |
| 2024 Interlagos | 22 | 32 | 1419.0 | False | True | True |
| 2024 Interlagos | 24 | 32 | 68.542 | False | True | True |
| 2024 Interlagos | 30 | 32 | 1422.7 | False | True | True |
| 2024 Interlagos | 31 | 32 | 1408.6 | False | True | True |
| 2024 Interlagos | 44 | 32 | 1425.7 | False | True | True |
| 2024 Interlagos | 50 | 32 | 1424.7 | False | True | True |
| 2024 Interlagos | 55 | 32 | 1424.6 | False | True | True |
| 2024 Interlagos | 63 | 32 | 1415.8 | False | True | True |
| 2024 Interlagos | 77 | 32 | 1422.0 | False | True | True |
| 2024 Interlagos | 81 | 32 | 1420.2 | False | True | True |
| 2024 Jeddah | 3 | 7 | 63.3 | False | False | True |
| 2024 Monte Carlo | 1 | 1 | 2372.6 | False | True | False |
| 2024 Monte Carlo | 2 | 1 | 2391.6 | False | True | False |
| 2024 Monte Carlo | 3 | 1 | 2385.8 | False | True | False |
| 2024 Monte Carlo | 4 | 1 | 2365.5 | False | True | False |
| 2024 Monte Carlo | 10 | 1 | 2381.8 | False | True | False |
| 2024 Monte Carlo | 14 | 1 | 2389.4 | False | True | False |
| 2024 Monte Carlo | 16 | 1 | 2358.0 | False | True | False |
| 2024 Monte Carlo | 18 | 1 | 2383.5 | False | True | False |
| 2024 Monte Carlo | 22 | 1 | 2377.5 | False | True | False |
| 2024 Monte Carlo | 23 | 1 | 2381.3 | False | True | False |
| 2024 Monte Carlo | 24 | 1 | 2386.4 | False | True | False |
| 2024 Monte Carlo | 44 | 1 | 2375.3 | False | True | False |
| 2024 Monte Carlo | 55 | 1 | 2327.0 | False | True | False |
| 2024 Monte Carlo | 63 | 1 | 2369.3 | False | True | False |
| 2024 Monte Carlo | 77 | 1 | 2394.0 | False | True | False |
| 2024 Monte Carlo | 81 | 1 | 2357.6 | False | True | False |
| 2024 Montreal | 24 | 44 | 65.5 | False | False | False |
| 2024 Sakhir | 77 | 30 | 74.7 | False | False | False |
| 2024 Shanghai | 18 | 26 | 93.2 | False | False | True |
| 2024 Suzuka | 1 | 1 | 1575.6 | False | True | False |
| 2024 Suzuka | 2 | 1 | 1585.2 | False | True | False |
| 2024 Suzuka | 4 | 1 | 1580.1 | False | True | False |
| 2024 Suzuka | 10 | 1 | 1586.7 | False | True | False |
| 2024 Suzuka | 11 | 1 | 1577.6 | False | True | False |
| 2024 Suzuka | 14 | 1 | 1580.9 | False | True | False |
| 2024 Suzuka | 16 | 1 | 1583.3 | False | True | False |
| 2024 Suzuka | 18 | 1 | 1585.9 | False | True | False |
| 2024 Suzuka | 20 | 1 | 1584.6 | False | True | False |
| 2024 Suzuka | 22 | 1 | 1584.5 | False | True | False |
| 2024 Suzuka | 24 | 1 | 1582.9 | False | True | False |
| 2024 Suzuka | 27 | 1 | 1580.8 | False | True | False |
| 2024 Suzuka | 31 | 1 | 1586.0 | False | True | False |
| 2024 Suzuka | 44 | 1 | 1580.6 | False | True | False |
| 2024 Suzuka | 55 | 1 | 1580.0 | False | True | False |
| 2024 Suzuka | 63 | 1 | 1581.2 | False | True | False |
| 2024 Suzuka | 77 | 1 | 1582.5 | False | True | False |
| 2024 Suzuka | 81 | 1 | 1580.2 | False | True | False |

`lane_duration` de todas: mín. 12.8, p50 23.3, p95 36.6, máx. 2394.0. Paradas en verde y de 60 s o menos (1181): mín. 15.7, p05 20.2, p50 23.3, p95 30.97, máx. 56.76.

## 5. Stints

### Vueltas por cantidad de stints que las cubren

Una vuelta la cubre un stint si `lap_start <= lap_number <= lap_end` (mismo piloto y sesión). Stints con `lap_end < lap_start` no cubren ninguna.

| stints_que_cubren | vueltas |
|---|---|
| 0 | 81 |
| 1 | 52812 |
| 2 | 1 |

Vueltas sin stint, por carrera (sólo carreras con alguna):

| year | circuito | session_key | sin_stint | sin_stint_y_validas | con_dos_o_mas | pilotos_afectados |
|---|---|---|---|---|---|---|
| 2024 | Jeddah | 9480 | 2 | 0 | 0 | 2 |
| 2024 | Melbourne | 9488 | 3 | 0 | 0 | 3 |
| 2024 | Suzuka | 9496 | 1 | 0 | 0 | 1 |
| 2024 | Shanghai | 9673 | 3 | 0 | 0 | 3 |
| 2024 | Miami | 9507 | 2 | 0 | 0 | 2 |
| 2024 | Imola | 9515 | 1 | 0 | 0 | 1 |
| 2024 | Montreal | 9531 | 5 | 0 | 0 | 5 |
| 2024 | Spielberg | 9550 | 2 | 0 | 0 | 2 |
| 2024 | Silverstone | 9558 | 1 | 0 | 0 | 1 |
| 2024 | Hungaroring | 9566 | 1 | 0 | 0 | 1 |
| 2024 | Spa-Francorchamps | 9574 | 1 | 0 | 0 | 1 |
| 2024 | Monza | 9590 | 1 | 0 | 0 | 1 |
| 2024 | Baku | 9598 | 4 | 0 | 0 | 4 |
| 2024 | Singapore | 9606 | 2 | 0 | 0 | 2 |
| 2024 | Austin | 9617 | 1 | 0 | 0 | 1 |
| 2024 | Mexico City | 9625 | 1 | 0 | 0 | 1 |
| 2024 | Interlagos | 9636 | 2 | 0 | 0 | 2 |
| 2024 | Las Vegas | 9644 | 2 | 0 | 0 | 2 |
| 2024 | Lusail | 9655 | 3 | 0 | 0 | 3 |
| 2024 | Yas Marina Circuit | 9662 | 3 | 0 | 0 | 3 |
| 2025 | Melbourne | 9693 | 4 | 0 | 1 | 4 |
| 2025 | Shanghai | 9998 | 1 | 0 | 0 | 1 |
| 2025 | Sakhir | 10014 | 1 | 0 | 0 | 1 |
| 2025 | Jeddah | 10022 | 1 | 0 | 0 | 1 |
| 2025 | Miami | 10033 | 3 | 0 | 0 | 3 |
| 2025 | Imola | 9987 | 2 | 0 | 0 | 2 |
| 2025 | Monte Carlo | 9979 | 2 | 0 | 0 | 2 |
| 2025 | Catalunya | 9971 | 2 | 0 | 0 | 2 |
| 2025 | Montreal | 9963 | 3 | 0 | 0 | 3 |
| 2025 | Spielberg | 9955 | 1 | 0 | 0 | 1 |
| 2025 | Silverstone | 9947 | 3 | 0 | 0 | 3 |
| 2025 | Hungaroring | 9928 | 1 | 0 | 0 | 1 |
| 2025 | Zandvoort | 9920 | 2 | 0 | 0 | 2 |
| 2025 | Monza | 9912 | 1 | 0 | 0 | 1 |
| 2025 | Austin | 9888 | 1 | 0 | 0 | 1 |
| 2025 | Mexico City | 9877 | 4 | 0 | 0 | 4 |
| 2025 | Interlagos | 9869 | 2 | 0 | 0 | 2 |
| 2025 | Las Vegas | 9858 | 2 | 0 | 0 | 2 |
| 2025 | Lusail | 9850 | 4 | 0 | 0 | 4 |

### Stints invertidos, solapado y de compuesto desconocido

| stints | invertidos | solapados | compuesto_fuera_de_lista |
|---|---|---|---|
| 2627 | 25 | 1 | 2 |

Stints invertidos (`lap_end < lap_start`), por forma:

| lap_start | lap_end | stint_number | compound | stints |
|---|---|---|---|---|
| 1 | 0 | 1 | MEDIUM | 11 |
| 1 | 0 | 1 | HARD | 8 |
| 3 | 2 | 3 | INTERMEDIATE | 2 |
| 4 | 3 | 5 | INTERMEDIATE | 2 |
| 1 | 0 | 1 | SOFT | 1 |
| 3 | 1 | 3 | INTERMEDIATE | 1 |

Vueltas dentro del rango invertido (entre `lap_end` y `lap_start`) y cuántas de ellas cubre otro stint válido; un rango vacío (1 a 0) no tiene vueltas:

| stints_invertidos | vueltas_en_el_rango | sin_otro_stint | con_un_stint | con_dos_o_mas |
|---|---|---|---|---|
| 25 | 31 | 0 | 30 | 1 |

Stints solapados y de compuesto desconocido, con las vueltas que cubren:

| year | circuito | session_key | driver_number | stint_number | compound | lap_start | lap_end | tyre_age_at_start | solapa | vueltas |
|---|---|---|---|---|---|---|---|---|---|---|
| 2024 | Lusail | 9655 | 31 | 1 | UNKNOWN | 1 | 1 | 0 | false | 1 |
| 2024 | Lusail | 9655 | 43 | 1 | UNKNOWN | 1 | 1 | 0 | false | 1 |
| 2025 | Melbourne | 9693 | 30 | 4 | INTERMEDIATE | 2 | 2 | 2 | true | 1 |

### Primer stint de cada piloto: `lap_start` y `tyre_age_at_start`

| lap_start | pilotos | edad_min | edad_p50 | edad_max | edad_nula | edad_mayor_0 |
|---|---|---|---|---|---|---|
| 1 | 957 | 0 | 0 | 6 | 0 | 147 |

`tyre_age_at_start` en los stints posteriores al primero, por compuesto:

| compound | stints | edad_0 | edad_mayor_0 | edad_max | edad_nula |
|---|---|---|---|---|---|
| HARD | 816 | 654 | 162 | 54 | 0 |
| MEDIUM | 474 | 364 | 110 | 19 | 0 |
| SOFT | 215 | 103 | 112 | 20 | 0 |
| INTERMEDIATE | 160 | 101 | 59 | 4 | 0 |
| WET | 5 | 2 | 3 | 15 | 0 |

Pilotos cuyo stint 1 no empieza donde se esperaría (`lap_start` distinto de 1):

_(sin filas)_

## 6. Vueltas

### Vuelta 1, vueltas sin `date_start` y vueltas sin duración

| vueltas | vuelta_1 | v1_sin_duracion | v1_marcada_salida | v1_p50 | v2_p50 | sin_date_start | sin_duracion | menor_60 | mayor_200 |
|---|---|---|---|---|---|---|---|---|---|
| 52894 | 956 | 56 | 20 | 101.7 | 98.9 | 33 | 140 | 0 | 46 |

Vueltas sin `date_start`: cuáles son (por número de vuelta):

| lap_number | vueltas | sin_dur | salidas |
|---|---|---|---|
| 1 | 33 | 14 | 0 |

### `lap_duration` por circuito

Sobre las vueltas con duración (todas) y sobre las que no son de entrada ni de salida de boxes ni están entre 60 y 200 s... esas últimas columnas dicen qué umbral sería razonable por circuito: `p50` y `p95` de las vueltas que no son de salida y cuya vuelta siguiente no es de salida (es decir, no son vueltas de entrada).

| circuito | carreras | vueltas | nulas | menor_60 | mayor_200 | min | p50 | p95 | p50_sin_boxes | p95_sin_boxes |
|---|---|---|---|---|---|---|---|---|---|---|
| Spielberg | 2 | 2535 | 7 | 0 | 0 | 67.7 | 71.0 | 86.9 | 71.0 | 73.2 |
| Zandvoort | 2 | 2791 | 4 | 0 | 0 | 72.3 | 76.4 | 104.7 | 76.4 | 100.6 |
| Montreal | 2 | 2621 | 8 | 0 | 0 | 74.1 | 78.6 | 115.1 | 78.0 | 101.4 |
| Monte Carlo | 2 | 2662 | 22 | 0 | 0 | 73.2 | 78.7 | 89.7 | 78.6 | 83.3 |
| Catalunya | 2 | 2514 | 3 | 0 | 0 | 75.7 | 81.1 | 98.6 | 81.0 | 84.3 |
| Imola | 2 | 2446 | 4 | 0 | 0 | 78.0 | 82.0 | 113.0 | 81.9 | 100.1 |
| Interlagos | 2 | 2389 | 8 | 0 | 17 | 72.4 | 82.3 | 116.0 | 82.1 | 110.4 |
| Mexico City | 2 | 2482 | 8 | 0 | 0 | 78.3 | 82.7 | 103.0 | 82.6 | 100.4 |
| Hungaroring | 2 | 2725 | 3 | 0 | 0 | 79.4 | 83.5 | 88.0 | 83.4 | 86.2 |
| Monza | 2 | 1985 | 3 | 0 | 0 | 80.9 | 84.3 | 89.9 | 84.2 | 86.7 |
| Lusail | 2 | 2014 | 9 | 0 | 0 | 82.4 | 86.7 | 140.4 | 86.5 | 135.8 |
| Melbourne | 2 | 1926 | 11 | 0 | 0 | 79.8 | 89.0 | 142.1 | 84.9 | 133.8 |
| Yas Marina Circuit | 2 | 2193 | 4 | 0 | 0 | 85.6 | 89.7 | 98.1 | 89.7 | 91.7 |
| Miami | 2 | 1671 | 5 | 0 | 0 | 89.7 | 92.8 | 116.6 | 92.7 | 109.9 |
| Jeddah | 2 | 1801 | 4 | 0 | 0 | 91.6 | 94.5 | 132.7 | 94.4 | 103.0 |
| Suzuka | 2 | 1967 | 4 | 0 | 18 | 91.0 | 95.0 | 114.6 | 94.7 | 99.8 |
| Las Vegas | 2 | 1828 | 6 | 0 | 0 | 93.4 | 97.6 | 113.5 | 97.4 | 103.6 |
| Sakhir | 2 | 2258 | 1 | 0 | 0 | 92.6 | 98.0 | 117.6 | 97.9 | 100.5 |
| Singapore | 2 | 2408 | 2 | 0 | 0 | 93.8 | 98.4 | 104.2 | 98.3 | 100.9 |
| Shanghai | 2 | 2099 | 5 | 0 | 1 | 95.1 | 99.8 | 139.3 | 99.5 | 134.1 |
| Austin | 2 | 2126 | 3 | 0 | 0 | 97.3 | 100.3 | 121.5 | 100.3 | 110.3 |
| Silverstone | 2 | 1789 | 8 | 0 | 0 | 88.3 | 101.4 | 147.4 | 100.4 | 151.7 |
| Baku | 2 | 1943 | 7 | 0 | 0 | 103.4 | 107.9 | 137.9 | 107.8 | 127.7 |
| Spa-Francorchamps | 2 | 1721 | 1 | 0 | 10 | 104.7 | 108.8 | 133.8 | 108.5 | 163.7 |

### Lluvia (`weather.rainfall`) y compuestos INTERMEDIATE y WET

La lluvia de una vuelta es la de la última medición de `weather` con fecha menor o igual al `date_start` de la vuelta (una medición por minuto aproximadamente).

| year | circuito | session_key | mediciones | con_lluvia | vueltas_con_lluvia | vueltas_sin_dato_de_clima | vueltas_inter_o_wet | lluvia_con_slicks | inter_o_wet_sin_lluvia |
|---|---|---|---|---|---|---|---|---|---|
| 2024 | Montreal | 9531 | 113 | 31 | 351 | 0 | 827 | 2 | 478 |
| 2024 | Catalunya | 9539 | 154 | 1 | 20 | 1 | 0 | 20 | 0 |
| 2024 | Spielberg | 9550 | 143 | 1 | 0 | 1 | 0 | 0 | 0 |
| 2024 | Silverstone | 9558 | 147 | 51 | 407 | 1 | 234 | 173 | 1 |
| 2024 | Interlagos | 9636 | 201 | 117 | 823 | 1 | 1135 | 0 | 314 |
| 2025 | Melbourne | 9693 | 178 | 58 | 274 | 0 | 683 | 29 | 440 |
| 2025 | Miami | 10033 | 149 | 5 | 50 | 19 | 0 | 50 | 0 |
| 2025 | Montreal | 9963 | 167 | 1 | 0 | 0 | 0 | 0 | 0 |
| 2025 | Silverstone | 9947 | 155 | 28 | 86 | 0 | 607 | 0 | 521 |
| 2025 | Spa-Francorchamps | 9939 | 223 | 102 | 0 | 0 | 20 | 0 | 20 |
| 2025 | Singapore | 9896 | 161 | 6 | 0 | 0 | 0 | 0 | 0 |

Compuestos de todas las vueltas (primer stint que las cubre):

| compound | vueltas |
|---|---|
| HARD | 24644 |
| MEDIUM | 19608 |
| SOFT | 5053 |
| INTERMEDIATE | 3471 |
| NULL | 81 |
| WET | 35 |
| UNKNOWN | 2 |

## 7. Circuitos y pilotos por carrera

### `circuit_key` frente a `circuit_short_name` (carreras de `sessions`)

| circuit_key | nombres | temporadas | carreras |
|---|---|---|---|
| 9 | ["Austin"] | ["2024","2025"] | 2 |
| 144 | ["Baku"] | ["2024","2025"] | 2 |
| 15 | ["Catalunya"] | ["2024","2025"] | 2 |
| 4 | ["Hungaroring"] | ["2024","2025"] | 2 |
| 6 | ["Imola"] | ["2024","2025"] | 2 |
| 14 | ["Interlagos"] | ["2024","2025"] | 2 |
| 149 | ["Jeddah"] | ["2024","2025"] | 2 |
| 152 | ["Las Vegas"] | ["2024","2025"] | 2 |
| 150 | ["Lusail"] | ["2024","2025"] | 2 |
| 10 | ["Melbourne"] | ["2024","2025"] | 2 |
| 65 | ["Mexico City"] | ["2024","2025"] | 2 |
| 151 | ["Miami"] | ["2024","2025"] | 2 |
| 22 | ["Monte Carlo"] | ["2024","2025"] | 2 |
| 23 | ["Montreal"] | ["2024","2025"] | 2 |
| 39 | ["Monza"] | ["2024","2025"] | 2 |
| 63 | ["Sakhir"] | ["2024","2025"] | 2 |
| 49 | ["Shanghai"] | ["2024","2025"] | 2 |
| 2 | ["Silverstone"] | ["2024","2025"] | 2 |
| 61 | ["Singapore"] | ["2024","2025"] | 2 |
| 7 | ["Spa-Francorchamps"] | ["2024","2025"] | 2 |
| 19 | ["Spielberg"] | ["2024","2025"] | 2 |
| 46 | ["Suzuka"] | ["2024","2025"] | 2 |
| 70 | ["Yas Marina Circuit"] | ["2024","2025"] | 2 |
| 55 | ["Zandvoort"] | ["2024","2025"] | 2 |

| caso | n |
|---|---|
| una clave con varios nombres | 0 |
| un nombre con varias claves | 0 |
| sesión y meeting con distinto nombre de circuito | 0 |
| sesión y meeting con distinta clave de circuito | 0 |

### Carreras con menos de 20 pilotos

| year | circuito | session_key | en_drivers | con_vueltas | con_paradas |
|---|---|---|---|---|---|
| 2024 | Melbourne | 9488 | 19 | 19 | 18 |
| 2024 | Interlagos | 9636 | 20 | 19 | 18 |
| 2025 | Miami | 10033 | 20 | 19 | 18 |
| 2025 | Catalunya | 9971 | 19 | 19 | 19 |

| carreras | temporadas | desde | hasta |
|---|---|---|---|
| 48 | 2 | 2024 | 2025 |

