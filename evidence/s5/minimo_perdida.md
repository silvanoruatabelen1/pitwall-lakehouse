# El mínimo de 10,8 s de pérdida en boxes

Consulta: [`consultas/minimo_perdida.sql`](consultas/minimo_perdida.resultado.md) y
[`consultas/brecha_ritmo_local.sql`](consultas/brecha_ritmo_local.resultado.md).

**La parada:** Russell (63), Mónaco 2025, vuelta 53. Entrada de 87,9 s, salida de 80,8 s y una
referencia de 78,94 s: 87,9 + 80,8 − 2 × 78,94 = 10,84 s. El paso por el carril duró 19,4 s.

**Es un dato válido, sesgado por el método, no un error de datos.** Las vueltas de la parada y de
alrededor existen en Silver, la salida está marcada, el paso entra en la vuelta 53 y no hay bandera
ni lluvia. Lo que falla es la referencia: es la mediana de **todo** el stint (59 vueltas limpias) y
Mónaco mejora unos 3 s de ritmo entre el principio y el final de un stint (combustible y evolución
de la pista). Las vueltas limpias que rodean la parada son de 76,28 s, no de 78,94 s. Con ese ritmo
local la pérdida sería de 16,2 s, en línea con el resto de Mónaco (16 a 23 s con la misma cuenta en las seis paradas de Mónaco entre las 8 más bajas).

**No es un caso aislado de ese circuito.** De las 8 pérdidas más bajas de la muestra principal, 6
quedan marcadas por tener una brecha de más de 2 s entre la referencia y el ritmo local (5 de Mónaco
y 1 de Bakú), y 6 de las 8 son de Mónaco. En toda la muestra la brecha mediana es −0,07 s (p05 −0,98, p95 +1,04) y sólo 9 de 1.011
paradas pasan de 2 s.

**Una anomalía aparte:** el carril de 19,4 s es unos 4,6 s menor que cualquier otra parada de la muestra
principal de Mónaco 2025 (23,6 a 25,9 s). Hay otra de ese tamaño en Ciudad de México 2025 (17,9 s contra 22,6 s de
mediana). No pude determinar la causa con estos datos, y no afecta la conclusión del método.

**Qué hice:**
- Agregué a `fct_pit_loss` `local_pace_s` (mediana de las vueltas limpias de las tres anteriores a
  la de entrada y las tres posteriores a la de salida), `baseline_gap_s` y `baseline_drift`
  (|brecha| > `baseline_drift_max_s`, 2 s, supuesto en `model_params`). La parada de Russell queda
  marcada y con su motivo en la fila.
- **No la excluyo de la cifra principal.** La excluiría sólo el 0,9 % de las paradas, y la mediana
  casi no cambia (22,61 s con las marcadas, 22,62 s sin ellas). Tampoco reemplazo la referencia por
  el ritmo local: daría 22,38 s y usa pocas vueltas (3 a 6) por parada. Queda como alternativa.
- El efecto se ve sobre todo en Mónaco, con 5 de 41 paradas marcadas.
