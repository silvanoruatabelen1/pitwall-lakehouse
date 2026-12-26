"""Paso 0 de S5 (sólo lectura): qué hay en pitwall.silver antes de escribir Gold.

Script de exploración, no es código de producción. Consulta el SQL warehouse; no crea ni modifica
nada. Imprime un informe en Markdown y lo guarda en evidence/s5/paso0.md.

    python exploration/s5_step0.py --profile pitwall

Las reglas de `race_control` que aparecen aquí (clasificación por mensaje y máquina de estados) son
las de H10 del contrato de datos, escritas en Python para medir. No son el código de Gold: el SQL
de Gold las reimplementa y el Paso de verificación compara ambas.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

from databricks.sdk import WorkspaceClient
from s3_verify import query

S = "pitwall.silver"
RACES = f"""SELECT session_key, meeting_key, year, circuit_key, circuit_short_name,
                   date_start, date_end
            FROM {S}.sessions
            WHERE session_name = 'Race' AND NOT coalesce(is_cancelled, false)"""
KNOWN = "('SOFT', 'MEDIUM', 'HARD', 'INTERMEDIATE', 'WET')"

REPORT: list[str] = []


def emit(text: str = "") -> None:
    print(text)
    REPORT.append(text)


def table(rows: list[dict], limit: int = 60) -> None:
    if not rows:
        emit("_(sin filas)_\n")
        return
    names = list(rows[0])
    emit("| " + " | ".join(names) + " |")
    emit("|" + "---|" * len(names))
    for row in rows[:limit]:
        emit("| " + " | ".join("NULL" if row[n] is None else str(row[n]) for n in names) + " |")
    if len(rows) > limit:
        emit(f"\n_({len(rows) - limit} filas más no mostradas)_")
    emit()


def ts(text: str) -> datetime:
    """Timestamp de la API de sentencias ('2024-03-02 15:03:18.684') a datetime con zona UTC."""
    text = text.replace("T", " ").replace("Z", "")
    fmt = "%Y-%m-%d %H:%M:%S.%f" if "." in text else "%Y-%m-%d %H:%M:%S"
    return datetime.strptime(text, fmt).replace(tzinfo=UTC)


def label(r: dict) -> str:
    return f"{r['year']} {r['circuit_short_name']} ({r['session_key']})"


# --------------------------------------------------------------------------------------------
# 1. Paradas, vuelta de salida y entrada
# --------------------------------------------------------------------------------------------
def section_stops(run) -> None:
    emit("## 1. Paradas y vueltas de salida, por carrera\n")
    emit(
        "L = `pit_stops.lap_number`. `L+1 marcada` = existe la vuelta L+1 con `is_pit_out_lap`; "
        "`L+1 sin marca` = existe pero no está marcada; `sin L+1` = no hay fila para L+1; "
        "`marcada en L` = la propia vuelta L está marcada como salida. Las dos últimas columnas "
        "cuentan vueltas de salida sin parada en L-1 (cobertura parcial de `pit`); la vuelta 1 "
        "se cuenta aparte porque la salida de la parrilla no es una parada.\n"
    )
    rows = run(
        f"""WITH races AS ({RACES}),
        j AS (
          SELECT p.session_key, p.driver_number, p.lap_number AS L,
                 l0.lap_number AS l0n, l0.is_pit_out_lap AS out0,
                 l1.lap_number AS l1n, l1.is_pit_out_lap AS out1
          FROM {S}.pit_stops p
          JOIN races r ON r.session_key = p.session_key
          LEFT JOIN {S}.laps l0 ON l0.session_key = p.session_key
                AND l0.driver_number = p.driver_number AND l0.lap_number = p.lap_number
          LEFT JOIN {S}.laps l1 ON l1.session_key = p.session_key
                AND l1.driver_number = p.driver_number AND l1.lap_number = p.lap_number + 1),
        a AS (SELECT session_key, count(*) AS paradas,
                     count_if(l1n IS NOT NULL AND out1) AS l1_marcada,
                     count_if(l1n IS NOT NULL AND NOT coalesce(out1, false)) AS l1_sin_marca,
                     count_if(l1n IS NULL) AS sin_l1,
                     count_if(coalesce(out0, false)) AS marcada_en_L,
                     count_if(l0n IS NULL) AS sin_vuelta_L
              FROM j GROUP BY session_key),
        o AS (SELECT l.session_key, count(*) AS salidas,
                     count_if(l.lap_number = 1) AS salidas_vuelta_1,
                     count_if(l.lap_number >= 2 AND q.lap_number IS NULL) AS salida_sin_parada_L_1
              FROM {S}.laps l
              LEFT JOIN {S}.pit_stops q ON q.session_key = l.session_key
                    AND q.driver_number = l.driver_number AND q.lap_number = l.lap_number - 1
              WHERE l.is_pit_out_lap GROUP BY l.session_key),
        n AS (SELECT session_key, sum(c) AS vueltas, count(*) AS pilotos,
                     sum(mx - c) AS faltantes
              FROM (SELECT session_key, driver_number, count(*) AS c, max(lap_number) AS mx
                    FROM {S}.laps GROUP BY session_key, driver_number)
              GROUP BY session_key)
        SELECT r.year, r.circuit_short_name AS circuito, r.session_key,
               coalesce(n.pilotos, 0) AS pilotos, coalesce(n.vueltas, 0) AS vueltas,
               coalesce(n.faltantes, 0) AS vueltas_faltantes,
               coalesce(a.paradas, 0) AS paradas, coalesce(a.l1_marcada, 0) AS l1_marcada,
               coalesce(a.l1_sin_marca, 0) AS l1_sin_marca, coalesce(a.sin_l1, 0) AS sin_l1,
               coalesce(a.marcada_en_L, 0) AS marcada_en_L,
               coalesce(a.sin_vuelta_L, 0) AS sin_vuelta_L,
               coalesce(o.salidas, 0) AS salidas, coalesce(o.salidas_vuelta_1, 0) AS salidas_v1,
               coalesce(o.salida_sin_parada_L_1, 0) AS salida_sin_parada
        FROM races r LEFT JOIN a ON a.session_key = r.session_key
        LEFT JOIN o ON o.session_key = r.session_key LEFT JOIN n ON n.session_key = r.session_key
        ORDER BY r.year, r.date_start"""
    )
    table(rows, 100)
    emit("`vueltas_faltantes`: huecos en `lap_number` por piloto (máximo menos filas).\n")
    total = Counter()
    for r in rows:
        for k in (
            "paradas",
            "l1_marcada",
            "l1_sin_marca",
            "sin_l1",
            "marcada_en_L",
            "salida_sin_parada",
            "salidas_v1",
        ):
            total[k] += int(r[k])
    emit(f"Totales: {dict(total)}. Carreras: {len(rows)}.\n")
    sin_pit = [label(r) for r in rows if int(r["paradas"]) == 0]
    emit(f"Carreras sin ninguna fila en `pit_stops`: {sin_pit or 'ninguna'}.\n")

    emit("### Contraste de `pit.date` con la ventana de la vuelta L\n")
    emit(
        "`desde_inicio_L` = pit.date menos `date_start` de L (s). `fin_L` = `lap_duration` de L o, "
        "si es nula, el `date_start` de L+1 menos el de L. Clase: antes de L / dentro de L / "
        "después del fin de L. `resto` = pit.date menos fin de L (s): negativo si cae antes de que "
        "termine la vuelta.\n"
    )
    rows = run(
        f"""WITH races AS ({RACES}),
        j AS (
          SELECT p.session_key, p.driver_number, p.lap_number AS L, p.date AS pit_date,
                 l0.lap_number AS l0n, l0.date_start AS ds0, l0.lap_duration AS dur0,
                 l1.date_start AS ds1
          FROM {S}.pit_stops p
          JOIN races r ON r.session_key = p.session_key
          LEFT JOIN {S}.laps l0 ON l0.session_key = p.session_key
                AND l0.driver_number = p.driver_number AND l0.lap_number = p.lap_number
          LEFT JOIN {S}.laps l1 ON l1.session_key = p.session_key
                AND l1.driver_number = p.driver_number AND l1.lap_number = p.lap_number + 1),
        m AS (SELECT *, (unix_micros(pit_date) - unix_micros(ds0)) / 1e6 AS off,
                     coalesce(dur0, (unix_micros(ds1) - unix_micros(ds0)) / 1e6) AS fin
              FROM j),
        c AS (SELECT *, off - fin AS resto,
                     CASE WHEN l0n IS NULL THEN '0 sin vuelta L'
                          WHEN ds0 IS NULL THEN '1 vuelta L sin date_start'
                          WHEN fin IS NULL THEN '2 sin fin de L (ni duración ni L+1)'
                          WHEN off < 0 THEN '3 antes de L'
                          WHEN off <= fin THEN '4 dentro de L'
                          ELSE '5 después del fin de L' END AS clase
              FROM m)
        SELECT clase, count(*) AS paradas,
               round(min(resto), 1) AS resto_min,
               round(percentile_approx(resto, 0.05), 1) AS resto_p05,
               round(percentile_approx(resto, 0.5), 1) AS resto_p50,
               round(percentile_approx(resto, 0.95), 1) AS resto_p95,
               round(max(resto), 1) AS resto_max
        FROM c GROUP BY clase ORDER BY clase"""
    )
    table(rows)
    emit("### Entrada estimada: `pit.date - lane_duration`\n")
    emit(
        "La tabla anterior muestra que `pit.date` no es la entrada: cae casi siempre después "
        "del fin de L. Si fuera el instante de salida del carril, la entrada sería "
        "`pit.date - lane_duration`. Se compara con el inicio de L+1 (sólo paradas de 60 s o "
        "menos con `date_start` en L y L+1). `antes_de_L1` = segundos entre esa entrada y el "
        "inicio de L+1.\n"
    )
    table(
        run(
            f"""WITH j AS (
              SELECT unix_micros(p.date) - p.lane_duration * 1e6 AS entrada,
                     unix_micros(l0.date_start) AS ds0, unix_micros(l1.date_start) AS ds1
              FROM {S}.pit_stops p
              JOIN ({RACES}) r ON r.session_key = p.session_key
              JOIN {S}.laps l0 ON l0.session_key = p.session_key
                   AND l0.driver_number = p.driver_number AND l0.lap_number = p.lap_number
              JOIN {S}.laps l1 ON l1.session_key = p.session_key
                   AND l1.driver_number = p.driver_number AND l1.lap_number = p.lap_number + 1
              WHERE l0.date_start IS NOT NULL AND l1.date_start IS NOT NULL
                AND p.lane_duration <= 60)
            SELECT CASE WHEN entrada < ds0 THEN '1 antes del inicio de L'
                        WHEN entrada < ds1 THEN '2 dentro de L'
                        ELSE '3 en L+1 o después' END AS clase,
                   count(*) AS paradas,
                   round(percentile_approx((ds1 - entrada) / 1e6, 0.05), 1) AS antes_de_L1_p05,
                   round(percentile_approx((ds1 - entrada) / 1e6, 0.5), 1) AS antes_de_L1_p50,
                   round(percentile_approx((ds1 - entrada) / 1e6, 0.95), 1) AS antes_de_L1_p95
            FROM j GROUP BY 1 ORDER BY 1"""
        )
    )
    rows = run(
        f"""WITH races AS ({RACES})
        SELECT p.session_key, p.driver_number, p.lap_number AS L, p.date AS pit_date,
               l0.date_start AS inicio_L, l0.lap_duration AS dur_L, l1.date_start AS inicio_L1,
               p.lane_duration
        FROM {S}.pit_stops p JOIN races r ON r.session_key = p.session_key
        JOIN {S}.laps l0 ON l0.session_key = p.session_key AND l0.driver_number = p.driver_number
              AND l0.lap_number = p.lap_number
        LEFT JOIN {S}.laps l1 ON l1.session_key = p.session_key
              AND l1.driver_number = p.driver_number AND l1.lap_number = p.lap_number + 1
        WHERE l0.date_start IS NOT NULL
          AND (p.date < l0.date_start OR p.date > coalesce(l1.date_start, l0.date_start))
        ORDER BY p.date LIMIT 25"""
    )
    emit("Paradas cuya fecha cae antes del inicio de L o después del inicio de L+1 (hasta 25):\n")
    table(rows)


# --------------------------------------------------------------------------------------------
# 2. Paradas consecutivas, vuelta 1, última vuelta
# --------------------------------------------------------------------------------------------
def section_edge_stops(run) -> None:
    emit("## 2. Paradas consecutivas, en la vuelta 1 o en la última, y sin vueltas después\n")
    rows = run(
        f"""WITH races AS ({RACES}),
        mx AS (SELECT session_key, max(lap_number) AS ultima FROM {S}.laps GROUP BY session_key),
        dm AS (SELECT session_key, driver_number, max(lap_number) AS ult_piloto
               FROM {S}.laps GROUP BY session_key, driver_number)
        SELECT r.year, r.circuit_short_name AS circuito, r.session_key,
               count(*) AS paradas,
               count_if(p.lap_number = 1) AS en_vuelta_1,
               count_if(p.lap_number = mx.ultima) AS en_ultima_de_la_carrera,
               count_if(p.lap_number >= dm.ult_piloto) AS en_ultima_del_piloto,
               count_if(q1.lap_number IS NOT NULL) AS seguida_en_L1,
               count_if(q1.lap_number IS NULL AND q2.lap_number IS NOT NULL) AS seguida_en_L2
        FROM {S}.pit_stops p JOIN races r ON r.session_key = p.session_key
        LEFT JOIN mx ON mx.session_key = p.session_key
        LEFT JOIN dm ON dm.session_key = p.session_key AND dm.driver_number = p.driver_number
        LEFT JOIN {S}.pit_stops q1 ON q1.session_key = p.session_key
              AND q1.driver_number = p.driver_number AND q1.lap_number = p.lap_number + 1
        LEFT JOIN {S}.pit_stops q2 ON q2.session_key = p.session_key
              AND q2.driver_number = p.driver_number AND q2.lap_number = p.lap_number + 2
        GROUP BY r.year, r.circuit_short_name, r.session_key, r.date_start
        HAVING count_if(p.lap_number = 1) + count_if(p.lap_number = mx.ultima)
             + count_if(p.lap_number >= dm.ult_piloto) + count_if(q1.lap_number IS NOT NULL)
             + count_if(q2.lap_number IS NOT NULL) > 0
        ORDER BY r.year, r.date_start"""
    )
    emit(
        "Carreras con alguna de estas situaciones (`seguida_en_L1`: el mismo piloto para en L y "
        "en L+1, así que la vuelta de salida de la primera es la de entrada de la segunda; "
        "`seguida_en_L2`: para en L+2 y no en L+1).\n"
    )
    table(rows)
    emit("### Paradas y cambio de stint\n")
    emit(
        "`con_cambio`: un stint termina en L y otro empieza en L+1. `sin_cambio`: el mismo stint "
        "cubre L y L+1 (paso por el carril sin cambiar de juego: sanción, reparación o paso "
        "bajo auto de seguridad).\n"
    )
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT CASE WHEN s1.lap_end = p.lap_number AND s2.lap_start = p.lap_number + 1
                        THEN 'con_cambio' WHEN s1.stint_number IS NULL THEN 'sin_stint_en_L'
                        ELSE 'sin_cambio' END AS caso, count(*) AS paradas
            FROM {S}.pit_stops p JOIN races r ON r.session_key = p.session_key
            LEFT JOIN {S}.stints s1 ON s1.session_key = p.session_key
                 AND s1.driver_number = p.driver_number
                 AND p.lap_number BETWEEN s1.lap_start AND s1.lap_end
            LEFT JOIN {S}.stints s2 ON s2.session_key = p.session_key
                 AND s2.driver_number = p.driver_number AND s2.stint_number = s1.stint_number + 1
            GROUP BY 1 ORDER BY 1"""
        )
    )
    emit("### Paradas consecutivas (L y L+1 del mismo piloto)\n")
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT r.year, r.circuit_short_name AS circuito, p.session_key, p.driver_number,
                   p.lap_number AS L, p.lane_duration AS lane_L,
                   q.lane_duration AS lane_L1,
                   l1.is_pit_out_lap AS L1_marcada, l1.lap_duration AS dur_L1
            FROM {S}.pit_stops p JOIN races r ON r.session_key = p.session_key
            JOIN {S}.pit_stops q ON q.session_key = p.session_key
                 AND q.driver_number = p.driver_number AND q.lap_number = p.lap_number + 1
            LEFT JOIN {S}.laps l1 ON l1.session_key = p.session_key
                 AND l1.driver_number = p.driver_number AND l1.lap_number = p.lap_number + 1
            ORDER BY r.year, p.session_key, p.driver_number, p.lap_number"""
        )
    )
    emit("### Paradas en la vuelta 1\n")
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT r.year, r.circuit_short_name AS circuito, p.session_key, p.driver_number,
                   p.lap_number AS L, p.lane_duration, l1.is_pit_out_lap AS L1_marcada
            FROM {S}.pit_stops p JOIN races r ON r.session_key = p.session_key
            LEFT JOIN {S}.laps l1 ON l1.session_key = p.session_key
                 AND l1.driver_number = p.driver_number AND l1.lap_number = p.lap_number + 1
            WHERE p.lap_number = 1 ORDER BY r.year, p.session_key, p.driver_number"""
        )
    )
    emit("### Última parada de cada piloto: qué vueltas quedan después\n")
    emit(
        "`filas_despues` = filas de `laps` con `lap_number > L`; `validas_despues` = las de esas "
        "con `lap_duration` entre 60 y 200 s (DQ-03).\n"
    )
    table(
        run(
            f"""WITH races AS ({RACES}),
            ls AS (SELECT p.session_key, p.driver_number, max(p.lap_number) AS L
                   FROM {S}.pit_stops p JOIN races r ON r.session_key = p.session_key
                   GROUP BY p.session_key, p.driver_number),
            d AS (SELECT ls.*, count(l.lap_number) AS filas_despues,
                         count_if(l.lap_duration BETWEEN 60 AND 200) AS validas_despues
                  FROM ls LEFT JOIN {S}.laps l ON l.session_key = ls.session_key
                       AND l.driver_number = ls.driver_number AND l.lap_number > ls.L
                  GROUP BY ls.session_key, ls.driver_number, ls.L)
            SELECT CASE WHEN filas_despues = 0 THEN 'a) sin filas después'
                        WHEN validas_despues = 0 THEN 'b) hay filas pero ninguna válida'
                        WHEN validas_despues < 3 THEN 'c) 1 o 2 válidas'
                        ELSE 'd) 3 o más válidas' END AS caso,
                   count(*) AS pilotos_con_parada
            FROM d GROUP BY 1 ORDER BY 1"""
        )
    )
    table(
        run(
            f"""WITH races AS ({RACES}),
            ls AS (SELECT p.session_key, p.driver_number, max(p.lap_number) AS L
                   FROM {S}.pit_stops p JOIN races r ON r.session_key = p.session_key
                   GROUP BY p.session_key, p.driver_number)
            SELECT ls.session_key, ls.driver_number, ls.L AS ultima_parada,
                   count(l.lap_number) AS filas_despues,
                   count_if(l.lap_duration BETWEEN 60 AND 200) AS validas_despues
            FROM ls LEFT JOIN {S}.laps l ON l.session_key = ls.session_key
                 AND l.driver_number = ls.driver_number AND l.lap_number > ls.L
            GROUP BY ls.session_key, ls.driver_number, ls.L
            HAVING count_if(l.lap_duration BETWEEN 60 AND 200) = 0
            ORDER BY ls.session_key, ls.driver_number LIMIT 30"""
        )
    )


# --------------------------------------------------------------------------------------------
# 3. race_control
# --------------------------------------------------------------------------------------------
NORMALIZE = "regexp_replace(regexp_replace(message, '[0-9]+', '#'), '\\\\([A-Z]{3}\\\\)', '(XXX)')"
KEYWORDS = "(?i)safety car|vsc|virtual"

SC_DEPLOY, SC_END, VSC_DEPLOY, VSC_END = "SC_DEPLOY", "SC_END", "VSC_DEPLOY", "VSC_END"
RED_START, RESTART, FINISH = "RED_START", "RESTART", "FINISH"


def classify(category: str, flag: str | None, message: str) -> str | None:
    """Clasificación por mensaje (H10), no por `category`. Provisoria: la mide este Paso 0."""
    m = message.strip().upper()
    if re.match(r"^(VIRTUAL SAFETY CAR|VSC) DEPLOYED", m):
        return VSC_DEPLOY
    if re.match(r"^(VIRTUAL SAFETY CAR|VSC) ENDING", m):
        return VSC_END
    if m.startswith("SAFETY CAR DEPLOYED"):
        return SC_DEPLOY
    if m.startswith("SAFETY CAR IN THIS LAP"):
        return SC_END
    if m == "SESSION ABORTED" or (flag or "").upper() == "RED" or m == "RED FLAG":
        return RED_START
    if m == "SESSION STARTED":
        return RESTART
    if m in ("SESSION FINISHED", "CHEQUERED FLAG"):
        return FINISH
    return None


def run_state_machine(events: list[tuple[datetime, str, str]], race_end: datetime | None):
    """Devuelve (períodos, anomalías). Un período es (tipo, inicio, fin, cierre)."""
    periods: list[tuple[str, datetime, datetime | None, str]] = []
    anomalies: Counter = Counter()
    sc = vsc = red = None
    finished = None
    for date, kind, _ in sorted(events):
        if finished is not None and kind != FINISH:
            anomalies["evento después de la bandera a cuadros"] += 1
            continue
        if kind == VSC_DEPLOY:
            if vsc:
                anomalies["VSC desplegado con VSC abierto"] += 1
            else:
                vsc = date
            if sc:
                anomalies["VSC desplegado con SC abierto"] += 1
        elif kind == VSC_END:
            if vsc:
                periods.append(("VSC", vsc, date, "mensaje de cierre"))
                vsc = None
            else:
                anomalies["cierre de VSC sin VSC abierto"] += 1
        elif kind == SC_DEPLOY:
            if vsc:
                periods.append(("VSC", vsc, date, "cerrado por SC"))
                vsc = None
            if sc:
                anomalies["SC desplegado con SC abierto"] += 1
            else:
                sc = date
        elif kind == SC_END:
            if sc:
                periods.append(("SC", sc, date, "mensaje de cierre"))
                sc = None
            else:
                anomalies["cierre de SC sin SC abierto"] += 1
        elif kind == RED_START:
            if red is None:
                red = date
        elif kind == RESTART:
            if red:
                periods.append(("ROJA", red, date, "SESSION STARTED"))
                red = None
        elif kind == FINISH:
            finished = finished or date
    end = finished or race_end
    for name, start in (("SC", sc), ("VSC", vsc), ("ROJA", red)):
        if start:
            periods.append((name, start, end, "SIN CIERRE"))
    return periods, anomalies


def section_race_control(run, races: list[dict]) -> dict[int, list]:
    emit("## 3. race_control\n")
    emit("### Mensajes por categoría\n")
    table(
        run(
            f"""SELECT category, count(*) AS mensajes, count(DISTINCT message) AS distintos,
                       count_if(flag IS NULL) AS sin_flag,
                       count_if(lap_number IS NULL) AS sin_vuelta
                FROM {S}.race_control GROUP BY category ORDER BY mensajes DESC"""
        )
    )
    emit("### Mensajes distintos de `category = SafetyCar`\n")
    table(
        run(
            f"""SELECT flag, message, count(*) AS veces, count(DISTINCT session_key) AS carreras
                FROM {S}.race_control WHERE category = 'SafetyCar'
                GROUP BY flag, message ORDER BY message"""
        )
    )
    emit("### Otras categorías que mencionan safety car, VSC o virtual\n")
    emit("Dígitos reemplazados por `#` y siglas de piloto por `(XXX)`.\n")
    table(
        run(
            f"""SELECT category, flag, {NORMALIZE} AS mensaje, count(*) AS veces
                FROM {S}.race_control
                WHERE category <> 'SafetyCar' AND message RLIKE '{KEYWORDS}'
                GROUP BY 1, 2, 3 ORDER BY 1, 3"""
        ),
        120,
    )
    emit("### Mensajes de banderas y estado de sesión (los que fijan la bandera roja)\n")
    table(
        run(
            f"""SELECT category, flag, {NORMALIZE} AS mensaje, count(*) AS veces
                FROM {S}.race_control
                WHERE category IN ('SessionStatus', 'Flag')
                  AND (category = 'SessionStatus' OR flag IN ('RED', 'CHEQUERED')
                       OR message RLIKE '(?i)red flag|chequered')
                GROUP BY 1, 2, 3 ORDER BY 1, 3"""
        ),
        80,
    )
    emit("### Otros mensajes que anuncian un relanzamiento\n")
    table(
        run(
            f"""SELECT category, {NORMALIZE} AS mensaje, count(*) AS veces
                FROM {S}.race_control
                WHERE category NOT IN ('SafetyCar', 'SessionStatus', 'Flag')
                  AND message RLIKE '(?i)resume|rolling start|restart|suspend'
                GROUP BY 1, 2 ORDER BY 1, 2"""
        ),
        60,
    )
    emit("### Mensajes de arranque y relanzamiento detrás del auto de seguridad, por carrera\n")
    pattern = (
        "(?i)start behind|formation lap will|start/finish straight|through the pit lane|"
        "stay out|suspended|rolling start|standing start|resume"
    )
    table(
        run(
            f"""SELECT s.year, s.circuit_short_name AS circuito, c.session_key, c.date,
                       c.lap_number, c.category, c.message
                FROM {S}.race_control c JOIN {S}.sessions s ON s.session_key = c.session_key
                WHERE s.session_name = 'Race' AND c.message RLIKE '{pattern}'
                ORDER BY c.session_key, c.date"""
        ),
        60,
    )
    emit("### Filas con `lap_number` nulo\n")
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT count(*) AS mensajes, count_if(c.lap_number IS NULL) AS lap_number_nulo,
                   count_if(c.lap_number IS NULL AND c.category = 'SafetyCar') AS nulo_en_safetycar
            FROM {S}.race_control c JOIN races r ON r.session_key = c.session_key"""
        )
    )
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT r.year, r.circuit_short_name AS circuito, c.session_key, c.category, c.message,
                   c.date FROM {S}.race_control c JOIN races r ON r.session_key = c.session_key
            WHERE c.lap_number IS NULL ORDER BY c.date LIMIT 25"""
        )
    )

    # Eventos para la máquina de estados (sólo los que la mueven).
    expected = int(
        run(
            f"""SELECT count(*) AS n FROM {S}.race_control
                WHERE category IN ('SafetyCar', 'SessionStatus') OR flag IN ('RED', 'CHEQUERED')
                   OR message RLIKE '(?i)^(red flag|chequered flag)'"""
        )[0]["n"]
    )
    fetched = run(
        f"""SELECT session_key, date, category, flag, message FROM {S}.race_control
            WHERE category IN ('SafetyCar', 'SessionStatus') OR flag IN ('RED', 'CHEQUERED')
               OR message RLIKE '(?i)^(red flag|chequered flag)'
            ORDER BY session_key, date"""
    )
    assert len(fetched) == expected, f"resultado truncado: {len(fetched)} de {expected}"
    by_session: dict[int, list] = defaultdict(list)
    sequences: dict[int, list] = defaultdict(list)
    for r in fetched:
        key = int(r["session_key"])
        kind = classify(r["category"], r["flag"], r["message"])
        if kind:
            by_session[key].append((ts(r["date"]), kind, r["message"]))
        sequences[key].append(r)

    emit("### Despliegues y cierres por carrera\n")
    emit(
        "Con la máquina de estados provisoria: un SC cierra un VSC abierto; roja = desde RED o "
        "SESSION ABORTED hasta SESSION STARTED; los períodos abiertos al final se cierran en "
        "la bandera a cuadros o en `date_end`.\n"
    )
    out_rows, periods_by_session = [], {}
    for r in races:
        key = int(r["session_key"])
        events = by_session.get(key, [])
        end = ts(r["date_end"]) if r["date_end"] else None
        periods, anomalies = run_state_machine(events, end)
        periods_by_session[key] = periods
        kinds = Counter(k for _, k, _ in events)
        open_ = Counter(p[0] for p in periods if p[3] == "SIN CIERRE")
        out_rows.append(
            {
                "año": r["year"],
                "circuito": r["circuit_short_name"],
                "session_key": key,
                "SC_desp": kinds[SC_DEPLOY],
                "SC_cierre": kinds[SC_END],
                "VSC_desp": kinds[VSC_DEPLOY],
                "VSC_cierre": kinds[VSC_END],
                "VSC_cerrado_por_SC": sum(1 for p in periods if p[3] == "cerrado por SC"),
                "SC_sin_cierre": open_["SC"],
                "VSC_sin_cierre": open_["VSC"],
                "roja_inicios": sum(1 for p in periods if p[0] == "ROJA"),
                "roja_sin_cierre": open_["ROJA"],
                "anomalías": "; ".join(f"{k}: {v}" for k, v in anomalies.items()) or "",
            }
        )
    table(out_rows, 100)
    totals = Counter()
    for row in out_rows:
        for k, v in row.items():
            if k not in ("año", "circuito", "session_key", "anomalías"):
                totals[k] += int(v)
    emit(f"Totales: {dict(totals)}.\n")

    emit("### Secuencias en las carreras con bandera roja o con períodos sin cierre\n")
    interesting = [
        int(row["session_key"])
        for row in out_rows
        if int(row["roja_inicios"]) or int(row["SC_sin_cierre"]) or int(row["VSC_sin_cierre"])
    ]
    names = {int(r["session_key"]): label(r) for r in races}
    for key in interesting:
        emit(f"**{names[key]}**\n")
        seq = [
            {
                "fecha": s["date"],
                "category": s["category"],
                "flag": s["flag"],
                "message": s["message"],
            }
            for s in sequences[key]
            if s["category"] != "Flag" or (s["flag"] or "") in ("RED", "CHEQUERED")
        ]
        table(seq, 60)
        emit(
            "Períodos: "
            + "; ".join(
                f"{p[0]} {p[1]:%H:%M:%S}→{p[2]:%H:%M:%S} ({p[3]})" if p[2] else f"{p[0]} sin fin"
                for p in periods_by_session[key]
            )
            + "\n"
        )
    return periods_by_session


# --------------------------------------------------------------------------------------------
# 4. lane_duration
# --------------------------------------------------------------------------------------------
def overlaps(a0: datetime, a1: datetime, periods, kinds) -> bool:
    return any(p[0] in kinds and p[2] and a0 <= p[2] and a1 >= p[1] for p in periods)


def section_lane(run, periods_by_session: dict[int, list]) -> None:
    emit("## 4. lane_duration\n")
    n = int(
        run(
            f"""WITH races AS ({RACES})
            SELECT count(*) AS n FROM {S}.pit_stops p JOIN races r USING (session_key)"""
        )[0]["n"]
    )
    rows = run(
        f"""WITH races AS ({RACES})
        SELECT p.session_key, r.year, r.circuit_short_name, p.driver_number, p.lap_number AS L,
               p.date AS pit_date, p.lane_duration, l0.date_start AS ds0, l0.lap_duration AS dur0,
               l1.date_start AS ds1, l1.lap_duration AS dur1
        FROM {S}.pit_stops p JOIN races r ON r.session_key = p.session_key
        LEFT JOIN {S}.laps l0 ON l0.session_key = p.session_key
              AND l0.driver_number = p.driver_number AND l0.lap_number = p.lap_number
        LEFT JOIN {S}.laps l1 ON l1.session_key = p.session_key
              AND l1.driver_number = p.driver_number AND l1.lap_number = p.lap_number + 1"""
    )
    assert len(rows) == n, f"resultado truncado: {len(rows)} de {n}"
    nulls = sum(1 for r in rows if r["lane_duration"] is None)
    emit(f"Paradas en carreras: {n}. `lane_duration` nula: {nulls}.\n")

    def window(r: dict) -> tuple[datetime, datetime] | None:
        """Desde el inicio de L hasta el fin de L+1: lo que abarcan la entrada y la salida."""
        if not r["ds0"]:
            return None
        start = ts(r["ds0"])
        if r["ds1"]:
            dur1 = timedelta(seconds=float(r["dur1"])) if r["dur1"] else timedelta(0)
            return start, ts(r["ds1"]) + dur1
        if r["dur0"]:
            return start, start + timedelta(seconds=float(r["dur0"]))
        return start, start

    classes = Counter()
    long_rows = []
    for r in rows:
        key = int(r["session_key"])
        periods = periods_by_session.get(key, [])
        entry = ts(r["pit_date"])
        win = window(r) or (entry, entry)
        lane = float(r["lane_duration"]) if r["lane_duration"] is not None else None
        long_ = lane is not None and lane > 60
        red_entry = overlaps(entry, entry, periods, ("ROJA",))
        red_win = overlaps(*win, periods, ("ROJA",))
        neutral_entry = overlaps(entry, entry, periods, ("SC", "VSC"))
        neutral_win = overlaps(*win, periods, ("SC", "VSC"))
        classes["paradas"] += 1
        classes["lane > 60 s"] += long_
        classes["entrada dentro de roja"] += red_entry
        classes["vueltas L o L+1 solapan con roja"] += red_win
        classes["entrada bajo SC o VSC"] += neutral_entry
        classes["vueltas L o L+1 solapan con SC o VSC"] += neutral_win
        classes["lane > 60 s y entrada dentro de roja"] += long_ and red_entry
        classes["lane > 60 s y vueltas solapan con roja"] += long_ and red_win
        classes["lane > 60 s, sin roja (ni entrada ni vueltas)"] += long_ and not red_win
        classes["lane > 60 s, sin roja y bajo SC o VSC"] += long_ and not red_win and neutral_win
        classes["roja (vueltas) y lane <= 60 s"] += red_win and not long_
        if long_:
            long_rows.append(
                {
                    "carrera": f"{r['year']} {r['circuit_short_name']}",
                    "piloto": r["driver_number"],
                    "L": r["L"],
                    "lane_duration": lane,
                    "entrada en roja": red_entry,
                    "vueltas solapan roja": red_win,
                    "bajo SC o VSC": neutral_win,
                }
            )
    table([{"concepto": k, "paradas": v} for k, v in classes.items()])
    emit("### Paradas de más de 60 s\n")
    long_rows.sort(key=lambda x: (x["carrera"], x["L"]))
    table(long_rows, 120)
    lanes = sorted(float(r["lane_duration"]) for r in rows if r["lane_duration"] is not None)
    green = sorted(
        float(r["lane_duration"])
        for r in rows
        if r["lane_duration"] is not None
        and float(r["lane_duration"]) <= 60
        and not overlaps(
            *(window(r) or (ts(r["pit_date"]),) * 2),
            periods_by_session.get(int(r["session_key"]), []),
            ("ROJA", "SC", "VSC"),
        )
    )

    def pct(xs: list[float], q: float) -> float:
        return round(xs[min(len(xs) - 1, int(q * len(xs)))], 2)

    emit(
        f"`lane_duration` de todas: mín. {pct(lanes, 0)}, p50 {pct(lanes, 0.5)}, "
        f"p95 {pct(lanes, 0.95)}, máx. {pct(lanes, 1)}. Paradas en verde y de 60 s o menos "
        f"({len(green)}): mín. {pct(green, 0)}, p05 {pct(green, 0.05)}, p50 {pct(green, 0.5)}, "
        f"p95 {pct(green, 0.95)}, máx. {pct(green, 1)}.\n"
    )


# --------------------------------------------------------------------------------------------
# 5. Stints
# --------------------------------------------------------------------------------------------
def section_stints(run) -> None:
    emit("## 5. Stints\n")
    emit("### Vueltas por cantidad de stints que las cubren\n")
    emit(
        "Una vuelta la cubre un stint si `lap_start <= lap_number <= lap_end` (mismo piloto y "
        "sesión). Stints con `lap_end < lap_start` no cubren ninguna.\n"
    )
    table(
        run(
            f"""WITH races AS ({RACES}),
            c AS (SELECT l.session_key, l.driver_number, l.lap_number, count(s.stint_number) AS k
                  FROM {S}.laps l JOIN races r ON r.session_key = l.session_key
                  LEFT JOIN {S}.stints s ON s.session_key = l.session_key
                       AND s.driver_number = l.driver_number
                       AND l.lap_number BETWEEN s.lap_start AND s.lap_end
                  GROUP BY l.session_key, l.driver_number, l.lap_number)
            SELECT k AS stints_que_cubren, count(*) AS vueltas FROM c GROUP BY k ORDER BY k"""
        )
    )
    emit("Vueltas sin stint, por carrera (sólo carreras con alguna):\n")
    table(
        run(
            f"""WITH races AS ({RACES}),
            c AS (SELECT l.session_key, l.driver_number, l.lap_number, l.lap_duration,
                         count(s.stint_number) AS k
                  FROM {S}.laps l JOIN races r ON r.session_key = l.session_key
                  LEFT JOIN {S}.stints s ON s.session_key = l.session_key
                       AND s.driver_number = l.driver_number
                       AND l.lap_number BETWEEN s.lap_start AND s.lap_end
                  GROUP BY l.session_key, l.driver_number, l.lap_number, l.lap_duration)
            SELECT r.year, r.circuit_short_name AS circuito, c.session_key,
                   count_if(k = 0) AS sin_stint, count_if(k = 0 AND lap_duration BETWEEN 60 AND 200)
                       AS sin_stint_y_validas, count_if(k >= 2) AS con_dos_o_mas,
                   count(DISTINCT CASE WHEN k = 0 THEN driver_number END) AS pilotos_afectados
            FROM c JOIN races r ON r.session_key = c.session_key
            GROUP BY r.year, r.circuit_short_name, c.session_key, r.date_start
            HAVING count_if(k <> 1) > 0 ORDER BY r.year, r.date_start"""
        )
    )
    emit("### Stints invertidos, solapado y de compuesto desconocido\n")
    table(
        run(
            f"""WITH races AS ({RACES}),
            s AS (SELECT s.* FROM {S}.stints s JOIN races r ON r.session_key = s.session_key)
            SELECT count(*) AS stints,
                   count_if(lap_end < lap_start) AS invertidos,
                   count_if(overlaps_previous_stint) AS solapados,
                   count_if(compound IS NULL OR compound NOT IN {KNOWN}) AS compuesto_fuera_de_lista
            FROM s"""
        )
    )
    emit("Stints invertidos (`lap_end < lap_start`), por forma:\n")
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT s.lap_start, s.lap_end, s.stint_number, s.compound, count(*) AS stints
            FROM {S}.stints s JOIN races r ON r.session_key = s.session_key
            WHERE s.lap_end < s.lap_start
            GROUP BY 1, 2, 3, 4 ORDER BY stints DESC, 1, 2"""
        )
    )
    emit(
        "Vueltas dentro del rango invertido (entre `lap_end` y `lap_start`) y cuántas de ellas "
        "cubre otro stint válido; un rango vacío (1 a 0) no tiene vueltas:\n"
    )
    table(
        run(
            f"""WITH races AS ({RACES}),
            inv AS (SELECT s.* FROM {S}.stints s JOIN races r ON r.session_key = s.session_key
                    WHERE s.lap_end < s.lap_start),
            v AS (SELECT i.session_key, i.driver_number, i.stint_number, l.lap_number,
                         count(o.stint_number) AS otros
                  FROM inv i JOIN {S}.laps l ON l.session_key = i.session_key
                       AND l.driver_number = i.driver_number
                       AND l.lap_number BETWEEN i.lap_end AND i.lap_start
                  LEFT JOIN {S}.stints o ON o.session_key = i.session_key
                       AND o.driver_number = i.driver_number AND o.lap_end >= o.lap_start
                       AND l.lap_number BETWEEN o.lap_start AND o.lap_end
                  GROUP BY i.session_key, i.driver_number, i.stint_number, l.lap_number)
            SELECT (SELECT count(*) FROM inv) AS stints_invertidos,
                   count(*) AS vueltas_en_el_rango,
                   count_if(otros = 0) AS sin_otro_stint, count_if(otros = 1) AS con_un_stint,
                   count_if(otros >= 2) AS con_dos_o_mas FROM v"""
        )
    )
    emit("Stints solapados y de compuesto desconocido, con las vueltas que cubren:\n")
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT r.year, r.circuit_short_name AS circuito, s.session_key, s.driver_number,
                   s.stint_number, s.compound, s.lap_start, s.lap_end, s.tyre_age_at_start,
                   s.overlaps_previous_stint AS solapa,
                   (SELECT count(*) FROM {S}.laps l WHERE l.session_key = s.session_key
                      AND l.driver_number = s.driver_number
                      AND l.lap_number BETWEEN s.lap_start AND s.lap_end) AS vueltas
            FROM {S}.stints s JOIN races r ON r.session_key = s.session_key
            WHERE s.overlaps_previous_stint OR s.compound IS NULL OR s.compound NOT IN {KNOWN}
            ORDER BY r.year, s.session_key, s.driver_number, s.stint_number"""
        )
    )
    emit("### Primer stint de cada piloto: `lap_start` y `tyre_age_at_start`\n")
    table(
        run(
            f"""WITH races AS ({RACES}),
            f AS (SELECT s.session_key, s.driver_number, min(s.stint_number) AS first_stint
                  FROM {S}.stints s JOIN races r ON r.session_key = s.session_key
                  GROUP BY s.session_key, s.driver_number)
            SELECT s.lap_start, count(*) AS pilotos, min(s.tyre_age_at_start) AS edad_min,
                   percentile_approx(s.tyre_age_at_start, 0.5) AS edad_p50,
                   max(s.tyre_age_at_start) AS edad_max,
                   count_if(s.tyre_age_at_start IS NULL) AS edad_nula,
                   count_if(s.tyre_age_at_start > 0) AS edad_mayor_0
            FROM f JOIN {S}.stints s ON s.session_key = f.session_key
                 AND s.driver_number = f.driver_number AND s.stint_number = f.first_stint
            GROUP BY s.lap_start ORDER BY pilotos DESC"""
        )
    )
    emit("`tyre_age_at_start` en los stints posteriores al primero, por compuesto:\n")
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT s.compound, count(*) AS stints,
                   count_if(s.tyre_age_at_start = 0) AS edad_0,
                   count_if(s.tyre_age_at_start > 0) AS edad_mayor_0,
                   max(s.tyre_age_at_start) AS edad_max,
                   count_if(s.tyre_age_at_start IS NULL) AS edad_nula
            FROM {S}.stints s JOIN races r ON r.session_key = s.session_key
            WHERE s.stint_number > 1 GROUP BY s.compound ORDER BY stints DESC"""
        )
    )
    emit("Pilotos cuyo stint 1 no empieza donde se esperaría (`lap_start` distinto de 1):\n")
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT s.session_key, s.driver_number, s.stint_number, s.lap_start, s.lap_end,
                   s.compound
            FROM {S}.stints s JOIN races r ON r.session_key = s.session_key
            WHERE s.stint_number = 1 AND s.lap_start <> 1
            ORDER BY s.session_key, s.driver_number LIMIT 30"""
        )
    )


# --------------------------------------------------------------------------------------------
# 6. Vueltas
# --------------------------------------------------------------------------------------------
def section_laps(run) -> None:
    emit("## 6. Vueltas\n")
    emit("### Vuelta 1, vueltas sin `date_start` y vueltas sin duración\n")
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT count(*) AS vueltas,
                   count_if(l.lap_number = 1) AS vuelta_1,
                   count_if(l.lap_number = 1 AND l.lap_duration IS NULL) AS v1_sin_duracion,
                   count_if(l.lap_number = 1 AND l.is_pit_out_lap) AS v1_marcada_salida,
                   round(percentile_approx(CASE WHEN l.lap_number = 1 THEN l.lap_duration END,
                                           0.5), 1) AS v1_p50,
                   round(percentile_approx(CASE WHEN l.lap_number = 2 THEN l.lap_duration END,
                                           0.5), 1) AS v2_p50,
                   count_if(l.date_start IS NULL) AS sin_date_start,
                   count_if(l.lap_duration IS NULL) AS sin_duracion,
                   count_if(l.lap_duration < 60) AS menor_60,
                   count_if(l.lap_duration > 200) AS mayor_200
            FROM {S}.laps l JOIN races r ON r.session_key = l.session_key"""
        )
    )
    emit("Vueltas sin `date_start`: cuáles son (por número de vuelta):\n")
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT l.lap_number, count(*) AS vueltas, count_if(l.lap_duration IS NULL) AS sin_dur,
                   count_if(l.is_pit_out_lap) AS salidas
            FROM {S}.laps l JOIN races r ON r.session_key = l.session_key
            WHERE l.date_start IS NULL GROUP BY 1 ORDER BY 1"""
        )
    )
    emit("### `lap_duration` por circuito\n")
    emit(
        "Sobre las vueltas con duración (todas) y sobre las que no son de entrada ni de salida "
        "de boxes ni están entre 60 y 200 s... esas últimas columnas dicen qué umbral sería "
        "razonable por circuito: `p50` y `p95` de las vueltas que no son de salida y cuya vuelta "
        "siguiente no es de salida (es decir, no son vueltas de entrada).\n"
    )
    table(
        run(
            f"""WITH races AS ({RACES}),
            l AS (SELECT r.circuit_key, r.circuit_short_name, r.year, l.*,
                         lead(l.is_pit_out_lap) OVER (PARTITION BY l.session_key, l.driver_number
                                                      ORDER BY l.lap_number) AS next_out
                  FROM {S}.laps l JOIN races r ON r.session_key = l.session_key),
            x AS (SELECT *, CASE WHEN NOT is_pit_out_lap AND NOT coalesce(next_out, false)
                                 THEN lap_duration END AS sin_boxes FROM l)
            SELECT circuit_short_name AS circuito, count(DISTINCT session_key) AS carreras,
                   count(*) AS vueltas, count_if(lap_duration IS NULL) AS nulas,
                   count_if(lap_duration < 60) AS menor_60,
                   count_if(lap_duration > 200) AS mayor_200,
                   round(min(lap_duration), 1) AS min,
                   round(percentile_approx(lap_duration, 0.5), 1) AS p50,
                   round(percentile_approx(lap_duration, 0.95), 1) AS p95,
                   round(percentile_approx(sin_boxes, 0.5), 1) AS p50_sin_boxes,
                   round(percentile_approx(sin_boxes, 0.95), 1) AS p95_sin_boxes
            FROM x GROUP BY circuit_key, circuit_short_name ORDER BY p50"""
        )
    )
    emit("### Lluvia (`weather.rainfall`) y compuestos INTERMEDIATE y WET\n")
    emit(
        "La lluvia de una vuelta es la de la última medición de `weather` con fecha menor o igual "
        "al `date_start` de la vuelta (una medición por minuto aproximadamente).\n"
    )
    table(
        run(
            f"""WITH races AS ({RACES}),
            lw AS (SELECT l.session_key, l.driver_number, l.lap_number,
                          max_by(w.rainfall, w.date) AS rain
                   FROM {S}.laps l JOIN races r ON r.session_key = l.session_key
                   LEFT JOIN {S}.weather w ON w.session_key = l.session_key
                        AND w.date <= l.date_start
                   GROUP BY l.session_key, l.driver_number, l.lap_number),
            ls AS (SELECT l.session_key, l.driver_number, l.lap_number,
                          min_by(s.compound, s.stint_number) AS compound
                   FROM {S}.laps l JOIN races r ON r.session_key = l.session_key
                   LEFT JOIN {S}.stints s ON s.session_key = l.session_key
                        AND s.driver_number = l.driver_number
                        AND l.lap_number BETWEEN s.lap_start AND s.lap_end
                   GROUP BY l.session_key, l.driver_number, l.lap_number),
            w AS (SELECT session_key, count(*) AS mediciones, count_if(rainfall) AS con_lluvia
                  FROM {S}.weather GROUP BY session_key)
            SELECT r.year, r.circuit_short_name AS circuito, r.session_key,
                   w.mediciones, w.con_lluvia,
                   count_if(lw.rain) AS vueltas_con_lluvia,
                   count_if(lw.rain IS NULL) AS vueltas_sin_dato_de_clima,
                   count_if(ls.compound IN ('INTERMEDIATE', 'WET')) AS vueltas_inter_o_wet,
                   count_if(lw.rain AND ls.compound IN ('SOFT', 'MEDIUM', 'HARD'))
                       AS lluvia_con_slicks,
                   count_if(NOT coalesce(lw.rain, false) AND ls.compound IN ('INTERMEDIATE', 'WET'))
                       AS inter_o_wet_sin_lluvia
            FROM races r JOIN lw ON lw.session_key = r.session_key
            JOIN ls ON ls.session_key = lw.session_key AND ls.driver_number = lw.driver_number
                 AND ls.lap_number = lw.lap_number
            LEFT JOIN w ON w.session_key = r.session_key
            GROUP BY r.year, r.circuit_short_name, r.session_key, r.date_start, w.mediciones,
                     w.con_lluvia
            HAVING count_if(lw.rain) > 0 OR count_if(ls.compound IN ('INTERMEDIATE', 'WET')) > 0
                   OR w.con_lluvia > 0
            ORDER BY r.year, r.date_start"""
        )
    )
    emit("Compuestos de todas las vueltas (primer stint que las cubre):\n")
    table(
        run(
            f"""WITH races AS ({RACES}),
            ls AS (SELECT l.session_key, l.driver_number, l.lap_number,
                          min_by(s.compound, s.stint_number) AS compound
                   FROM {S}.laps l JOIN races r ON r.session_key = l.session_key
                   LEFT JOIN {S}.stints s ON s.session_key = l.session_key
                        AND s.driver_number = l.driver_number
                        AND l.lap_number BETWEEN s.lap_start AND s.lap_end
                   GROUP BY l.session_key, l.driver_number, l.lap_number)
            SELECT compound, count(*) AS vueltas FROM ls GROUP BY 1 ORDER BY 2 DESC"""
        )
    )


# --------------------------------------------------------------------------------------------
# 7. Circuitos y pilotos por carrera
# --------------------------------------------------------------------------------------------
def section_circuits(run) -> None:
    emit("## 7. Circuitos y pilotos por carrera\n")
    emit("### `circuit_key` frente a `circuit_short_name` (carreras de `sessions`)\n")
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT circuit_key, collect_set(circuit_short_name) AS nombres,
                   collect_set(year) AS temporadas, count(*) AS carreras
            FROM races GROUP BY circuit_key ORDER BY nombres[0]"""
        ),
        80,
    )
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT 'una clave con varios nombres' AS caso, count(*) AS n FROM (
                SELECT circuit_key FROM races GROUP BY 1
                HAVING count(DISTINCT circuit_short_name) > 1)
            UNION ALL
            SELECT 'un nombre con varias claves', count(*) FROM (
                SELECT circuit_short_name FROM races GROUP BY 1
                HAVING count(DISTINCT circuit_key) > 1)
            UNION ALL
            SELECT 'sesión y meeting con distinto nombre de circuito', count(*)
            FROM races r JOIN {S}.meetings m ON m.meeting_key = r.meeting_key
            WHERE m.circuit_short_name <> r.circuit_short_name
            UNION ALL
            SELECT 'sesión y meeting con distinta clave de circuito', count(*)
            FROM races r JOIN {S}.meetings m ON m.meeting_key = r.meeting_key
            WHERE m.circuit_key <> r.circuit_key"""
        )
    )
    emit("### Carreras con menos de 20 pilotos\n")
    table(
        run(
            f"""WITH races AS ({RACES}),
            d AS (SELECT session_key, count(*) AS en_drivers FROM {S}.drivers GROUP BY 1),
            l AS (SELECT session_key, count(DISTINCT driver_number) AS con_vueltas
                  FROM {S}.laps GROUP BY 1),
            p AS (SELECT session_key, count(DISTINCT driver_number) AS con_paradas
                  FROM {S}.pit_stops GROUP BY 1)
            SELECT r.year, r.circuit_short_name AS circuito, r.session_key,
                   coalesce(d.en_drivers, 0) AS en_drivers,
                   coalesce(l.con_vueltas, 0) AS con_vueltas,
                   coalesce(p.con_paradas, 0) AS con_paradas
            FROM races r LEFT JOIN d ON d.session_key = r.session_key
            LEFT JOIN l ON l.session_key = r.session_key
            LEFT JOIN p ON p.session_key = r.session_key
            WHERE coalesce(d.en_drivers, 0) < 20 OR coalesce(l.con_vueltas, 0) < 20
            ORDER BY r.year, r.date_start"""
        )
    )
    table(
        run(
            f"""WITH races AS ({RACES})
            SELECT count(*) AS carreras, count(DISTINCT year) AS temporadas,
                   min(year) AS desde, max(year) AS hasta FROM races"""
        )
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--out", type=Path, default=Path("evidence/s5/paso0.md"))
    args = parser.parse_args()

    w = WorkspaceClient(profile=args.profile)
    warehouse = next(iter(w.warehouses.list())).id

    def run(statement: str) -> list[dict]:
        return query(w, warehouse, statement)

    emit("# S5, Paso 0: qué hay en `pitwall.silver` antes de escribir Gold\n")
    emit(
        "Generado por `python exploration/s5_step0.py` el "
        f"{datetime.now(UTC):%d/%m/%Y %H:%M} UTC "
        "contra `pitwall.silver` (sólo lectura). Datos: [OpenF1](https://openf1.org/), licencia "
        "CC BY-NC-SA 4.0. Carrera = `session_name = 'Race'` y no cancelada.\n"
    )
    races = run(f"SELECT * FROM ({RACES}) ORDER BY year, date_start")
    emit(f"Carreras en `sessions`: {len(races)}.\n")
    section_stops(run)
    section_edge_stops(run)
    periods = section_race_control(run, races)
    section_lane(run, periods)
    section_stints(run)
    section_laps(run)
    section_circuits(run)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(REPORT) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
