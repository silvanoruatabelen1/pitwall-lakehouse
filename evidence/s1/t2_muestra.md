# T2. Muestra estratificada

Generado por `python -m exploration.run_s1`. Datos: [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0.

| session_key | Año | Circuito | session_name | Roja | Lluvia | SC | VSC | Motivo |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 9472 | 2024 | Sakhir | Race | no | no | no | no | línea base |
| 9672 | 2024 | Shanghai | Sprint | no | no | no | no | par sprint/carrera de Shanghai 2024 |
| 9673 | 2024 | Shanghai | Race | no | no | sí | sí | par sprint/carrera de Shanghai 2024 |
| 7787 | 2023 | Melbourne | Race | sí | no | sí | sí | candidata por condiciones |
| 9149 | 2023 | Zandvoort | Race | sí | sí | sí | sí | candidata por condiciones |
| 9636 | 2024 | Interlagos | Race | sí | sí | sí | sí | candidata por condiciones |
| 9693 | 2025 | Melbourne | Race | no | sí | sí | no | candidata por condiciones |
| 9947 | 2025 | Silverstone | Race | no | sí | sí | sí | candidata por condiciones |
| 11234 | 2026 | Melbourne | Race | no | no | no | sí | primera carrera 2026 |
| 11428 | 2026 | Lusail | Race | no | no | no | sí | última carrera 2026 |

Sesiones: 10 (9 con `session_name = Race`). Carreras con cada condición: bandera roja 3, lluvia 4, auto de seguridad 6, virtual 7.

La selección es intencional, no aleatoria: sirve para cubrir casos, no para estimar frecuencias.
