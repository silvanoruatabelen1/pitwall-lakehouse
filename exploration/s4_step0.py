"""Paso 0 de S4 (sólo lectura): qué hay en pitwall.bronze antes de escribir Silver.

Script de exploración, no es código de producción. Consulta el SQL warehouse y lee el manifiesto;
no crea ni modifica nada. Imprime un informe en Markdown y lo guarda en evidence/s4/paso0.md.

    python exploration/s4_step0.py --profile pitwall

Los diagnósticos que dependen de "la última extracción" usan la regla de SPEC-003 §7 escrita en SQL
(archivo más reciente de cada directorio de extracción, orden por _file_modified_at y después por
_source_file), para medir sobre lo que Silver va a recibir y no sobre todo Bronze.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from databricks.sdk import WorkspaceClient
from s3_verify import MANIFEST, query

from pitwall.bronze import ENDPOINTS
from pitwall.expected import BY_KEY, latest_succeeded

SCHEMA = "pitwall.bronze"
KEYS = {
    "meetings": ["meeting_key"],
    "sessions": ["session_key"],
    "drivers": ["session_key", "driver_number"],
    "laps": ["session_key", "driver_number", "lap_number"],
    "stints": ["session_key", "driver_number", "stint_number"],
    "pit": ["session_key", "driver_number", "lap_number"],
    "race_control": ["session_key", "date", "message"],
    "weather": ["session_key", "date"],
}
DATE_COLUMNS = {
    "meetings": ["date_start", "date_end"],
    "sessions": ["date_start", "date_end"],
    "laps": ["date_start"],
    "pit": ["date"],
    "race_control": ["date"],
    "weather": ["date"],
}
COMPOUNDS = ("SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET")
# El directorio del archivo (temporada y session_key en la ruta) identifica una extracción.
PATH_SESSION = "regexp_replace(_source_file, '/[^/]*$', '')"
# Un offset explícito al final (Z o ±hh:mm); sin él el texto se leería en la zona de la sesión.
HAS_OFFSET = r"'(Z|[+-][0-9][0-9]:[0-9][0-9])$'"

REPORT: list[str] = []


def emit(text: str = "") -> None:
    print(text)
    REPORT.append(text)


def table(rows: list[dict], limit: int = 40) -> None:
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


def latest(name: str, columns: str = "*") -> str:
    """Filas de la última extracción de cada (temporada, session_key de la ruta) de una tabla."""
    return f"""(SELECT {columns} FROM (
        SELECT *, rank() OVER (PARTITION BY {PATH_SESSION}
                               ORDER BY _file_modified_at DESC, _source_file DESC) AS _rk
        FROM {SCHEMA}.{name}) WHERE _rk = 1)"""


def not_null(columns: list[str]) -> str:
    return " AND ".join(f"{c} IS NOT NULL" for c in columns)


def section_describe(run) -> dict[str, dict[str, str]]:
    emit("## 1. Esquemas, fechas y rainfall\n")
    types: dict[str, dict[str, str]] = {}
    for name in ENDPOINTS:
        rows = run(f"DESCRIBE TABLE {SCHEMA}.{name}")
        # Las filas de metadatos (`# Clustering Information`...) empiezan con «#» y no son columnas.
        columns = []
        for r in rows:
            if not r["col_name"] or r["col_name"].startswith("#"):
                break
            columns.append(r)
        types[name] = {r["col_name"]: r["data_type"] for r in columns}
        emit(f"**{name}**: " + ", ".join(f"`{c}` {t}" for c, t in types[name].items()) + "\n")

    emit("### Fechas que no parsean a timestamp\n")
    found = []
    for name, columns in DATE_COLUMNS.items():
        for column in columns:
            text = f"CAST({column} AS STRING)"
            row = run(
                f"""SELECT count_if({column} IS NOT NULL) AS no_nulas,
                           count_if({column} IS NOT NULL AND try_cast({text} AS TIMESTAMP) IS NULL)
                               AS no_parsean,
                           count_if({column} IS NOT NULL AND NOT {text} RLIKE {HAS_OFFSET})
                               AS sin_offset
                    FROM {SCHEMA}.{name}"""
            )[0]
            found.append({"tabla": name, "columna": column, "tipo": types[name].get(column), **row})
            if int(row["no_parsean"]):
                sample = run(
                    f"""SELECT DISTINCT {column} AS valor FROM {SCHEMA}.{name}
                        WHERE {column} IS NOT NULL AND try_cast({text} AS TIMESTAMP) IS NULL
                        LIMIT 5"""
                )
                emit(f"Muestra de {name}.{column} que no parsea: {[r['valor'] for r in sample]}\n")
    table(found)

    emit("### Valores de weather.rainfall\n")
    table(
        run(
            f"""SELECT typeof(rainfall) AS tipo, rainfall, count(*) AS filas
                FROM {SCHEMA}.weather GROUP BY 1, 2 ORDER BY 3 DESC"""
        )
    )
    return types


def section_null_keys(run) -> None:
    emit("## 2. Nulos en las columnas de clave\n")
    rows = []
    for name, keys in KEYS.items():
        columns = ["season", *keys]
        counts = ", ".join(f"count_if({c} IS NULL) AS nulos_{c}" for c in columns)
        extra = ", count_if(trim(message) = '') AS message_vacio" if "message" in keys else ""
        any_null = " OR ".join(f"{c} IS NULL" for c in keys)
        row = run(
            f"""SELECT count(*) AS filas, {counts}, count_if({any_null}) AS con_clave_nula{extra}
                FROM {SCHEMA}.{name}"""
        )[0]
        rows.append({"tabla": name, **{k: v for k, v in row.items() if v != "0" or k == "filas"}})
    emit("Sólo se muestran las columnas con algún nulo (más `filas`).\n")
    table(rows)


def section_duplicates(run) -> None:
    emit("## 3. Claves repetidas\n")
    emit(
        "Claves no nulas. «Dentro de un archivo»: la clave aparece más de una vez en un mismo "
        "`_source_file`. «Entre archivos»: aparece en más de un archivo. «Antes» = todo Bronze; "
        "«después» = sólo la última extracción de cada (temporada, sesión), regla de SPEC-003 §7.\n"
    )
    summary = []
    for name, keys in KEYS.items():
        for label, source in (("antes", f"{SCHEMA}.{name}"), ("después", latest(name))):
            cols = ", ".join(keys)
            row = run(
                f"""WITH k AS (
                      SELECT {cols}, _source_file, count(*) AS n_archivo
                      FROM {source} WHERE {not_null(keys)} GROUP BY {cols}, _source_file),
                    g AS (
                      SELECT {cols}, count(*) AS archivos, sum(n_archivo) AS filas,
                             max(n_archivo) AS max_en_archivo
                      FROM k GROUP BY {cols})
                    SELECT count(*) AS claves,
                           count_if(max_en_archivo > 1) AS claves_repetidas_en_archivo,
                           coalesce(sum(CASE WHEN max_en_archivo > 1 THEN filas - archivos END), 0)
                               AS filas_sobrantes_en_archivo,
                           count_if(archivos > 1) AS claves_en_varios_archivos,
                           coalesce(sum(CASE WHEN archivos > 1 THEN archivos - 1 END), 0)
                               AS archivos_sobrantes
                    FROM g"""
            )[0]
            summary.append({"tabla": name, "momento": label, **row})
    table(summary)

    # Con la fecha parseada: dos textos distintos del mismo instante serían una clave repetida.
    emit("### Claves con la fecha parseada (¿textos distintos del mismo instante?)\n")
    parsed = []
    for name in ("race_control", "weather"):
        keys = KEYS[name]
        raw = ", ".join(keys)
        fixed = ", ".join("try_cast(date AS TIMESTAMP)" if k == "date" else k for k in keys)
        source = latest(name)
        row = run(
            f"""SELECT
                  (SELECT count(*) FROM (SELECT {raw} FROM {source} WHERE {not_null(keys)}
                                         GROUP BY {raw} HAVING count(*) > 1)) AS repetidas_texto,
                  (SELECT count(*) FROM (SELECT {fixed} FROM {source} WHERE {not_null(keys)}
                                         GROUP BY {fixed} HAVING count(*) > 1)) AS repetidas_ts"""
        )[0]
        parsed.append({"tabla": name, **row})
    table(parsed)

    for name in ("race_control", "pit"):
        keys = KEYS[name]
        cols = ", ".join(keys)
        emit(f"### {name}: filas repetidas completas (antes de la regla de última extracción)\n")
        count = run(
            f"""SELECT count(*) AS claves FROM (
                  SELECT {cols} FROM {SCHEMA}.{name} WHERE {not_null(keys)}
                  GROUP BY {cols} HAVING count(*) > 1)"""
        )[0]["claves"]
        emit(f"Claves repetidas: {count}. Hasta 30 filas, ordenadas por clave:\n")
        join = " AND ".join(f"t.{k} <=> d.{k}" for k in keys)
        table(
            run(
                f"""SELECT t.* FROM {SCHEMA}.{name} t
                    JOIN (SELECT {cols} FROM {SCHEMA}.{name} WHERE {not_null(keys)}
                          GROUP BY {cols} HAVING count(*) > 1) d ON {join}
                    ORDER BY {", ".join("t." + k for k in keys)}, t._source_file LIMIT 30"""
            ),
            limit=30,
        )


def section_sessions(run) -> None:
    emit("## 4. sessions: session_name e is_cancelled\n")
    table(
        run(
            f"""SELECT session_name, session_type, is_cancelled, count(*) AS filas,
                       count(DISTINCT session_key) AS sesiones
                FROM {latest("sessions")} GROUP BY 1, 2, 3 ORDER BY 1, 2, 3"""
        )
    )


def section_dq(run) -> None:
    emit("## 5. Reglas de calidad sobre la última extracción\n")
    emit("### DQ-03: laps.lap_duration nulo o fuera de 60-200 s\n")
    table(
        run(
            f"""SELECT count(*) AS vueltas,
                       count_if(lap_duration IS NULL) AS nulas,
                       count_if(lap_duration < 60) AS menores_a_60,
                       count_if(lap_duration > 200) AS mayores_a_200,
                       count_if(lap_duration BETWEEN 60 AND 200) AS en_rango
                FROM {latest("laps")}"""
        )
    )

    emit("### DQ-04: stints.compound (todos los valores)\n")
    in_set = ", ".join(f"'{c}'" for c in COMPOUNDS)
    table(
        run(
            f"""SELECT compound, compound IN ({in_set}) AS en_el_conjunto, count(*) AS filas
                FROM {latest("stints")} GROUP BY 1, 2 ORDER BY 3 DESC"""
        )
    )

    emit("### DQ-05: stints, nulos y solapamientos de lap_start/lap_end por piloto\n")
    stints = latest("stints")
    clean = f"(SELECT * FROM {stints} WHERE {not_null(KEYS['stints'])})"
    table(
        run(
            f"""SELECT count(*) AS stints,
                       count_if(lap_start IS NULL) AS lap_start_nulo,
                       count_if(lap_end IS NULL) AS lap_end_nulo,
                       count_if(lap_end < lap_start) AS fin_antes_del_inicio
                FROM {stints}"""
        )
    )
    table(
        run(
            f"""SELECT count(*) AS pares_solapados,
                       count(DISTINCT a.session_key, a.driver_number) AS pilotos_afectados,
                       count(DISTINCT a.session_key) AS sesiones_afectadas
                FROM (SELECT DISTINCT session_key, driver_number, stint_number, lap_start, lap_end
                      FROM {clean}) a
                JOIN (SELECT DISTINCT session_key, driver_number, stint_number, lap_start, lap_end
                      FROM {clean}) b
                  ON a.session_key = b.session_key AND a.driver_number = b.driver_number
                     AND a.stint_number < b.stint_number
                WHERE a.lap_start <= b.lap_end AND b.lap_start <= a.lap_end"""
        )
    )

    emit(
        "### DQ-06: huérfanos (claves no nulas sin sesión o sin piloto en su tabla de referencia)\n"
    )
    orphans = []
    for name in ("laps", "stints", "pit"):
        orphans.append(
            {
                "tabla": name,
                **run(
                    f"""SELECT count(*) AS filas,
                               count_if(s.session_key IS NULL) AS sin_sesion,
                               count_if(d.session_key IS NULL) AS sin_piloto,
                               count_if(s.session_key IS NULL OR d.session_key IS NULL)
                                   AS huerfanas
                        FROM (SELECT * FROM {latest(name)} WHERE {not_null(KEYS[name])}) t
                        LEFT JOIN (SELECT DISTINCT session_key FROM {latest("sessions")}
                                   WHERE session_key IS NOT NULL) s
                               ON t.session_key = s.session_key
                        LEFT JOIN (SELECT DISTINCT session_key, driver_number
                                   FROM {latest("drivers")}
                                   WHERE {not_null(KEYS["drivers"])}) d
                               ON t.session_key = d.session_key
                                  AND t.driver_number = d.driver_number"""
                )[0],
            }
        )
    table(orphans)
    emit("Sesiones con huérfanas (hasta 15):\n")
    table(
        run(
            f"""SELECT 'laps' AS tabla, t.session_key, count(*) AS huerfanas,
                       count(DISTINCT t.driver_number) AS pilotos
                FROM (SELECT * FROM {latest("laps")} WHERE {not_null(KEYS["laps"])}) t
                LEFT JOIN (SELECT DISTINCT session_key, driver_number FROM {latest("drivers")}
                           WHERE {not_null(KEYS["drivers"])}) d
                       ON t.session_key = d.session_key AND t.driver_number = d.driver_number
                WHERE d.session_key IS NULL GROUP BY 2 ORDER BY 3 DESC LIMIT 15"""
        ),
        limit=15,
    )

    emit("### DQ-07: sesiones con vueltas de salida de boxes y sin filas en pit\n")
    table(
        run(
            f"""WITH a AS (
                  SELECT session_key, count_if(CAST(is_pit_out_lap AS STRING) = 'true') AS salidas
                  FROM {latest("laps")} WHERE session_key IS NOT NULL GROUP BY 1),
                p AS (SELECT session_key, count(*) AS filas_pit FROM {latest("pit")}
                      WHERE session_key IS NOT NULL GROUP BY 1)
                SELECT a.session_key, s.year, s.circuit_short_name, s.session_name, a.salidas,
                       coalesce(p.filas_pit, 0) AS filas_pit
                FROM a LEFT JOIN p ON a.session_key = p.session_key
                       LEFT JOIN {latest("sessions")} s ON a.session_key = s.session_key
                WHERE a.salidas > 0 AND coalesce(p.filas_pit, 0) = 0 ORDER BY 1"""
        )
    )


def bronze_latest_files(run, name: str) -> dict[tuple[str, str], str]:
    rows = run(
        f"""SELECT cast(season AS STRING) AS season,
                   regexp_extract(_source_file, 'session_key=([0-9]+)', 1) AS sk,
                   _source_file AS f,
                   cast(max(_file_modified_at) AS STRING) AS m
            FROM {SCHEMA}.{name} GROUP BY 1, 2, 3"""
    )
    best: dict[tuple[str, str], tuple[str, str]] = {}
    for r in rows:
        key = (r["season"], r["sk"] or "")
        candidate = (r["m"], r["f"])
        if key not in best or candidate > best[key]:
            best[key] = candidate
    return {key: value[1].removeprefix("dbfs:") for key, value in best.items()}


def emptied_after_rows(lines: list[dict]) -> bool:
    """Una extracción SUCCEEDED con 0 filas posterior a otra SUCCEEDED con filas."""
    had_rows = False
    for line in lines:
        if line["status"] != "SUCCEEDED":
            continue
        if line["record_count"] == 0 and had_rows:
            return True
        had_rows = had_rows or line["record_count"] > 0
    return False


def section_manifest(w: WorkspaceClient, run) -> None:
    emit("## 6. Manifiesto\n")
    text = w.files.download(MANIFEST).contents.read().decode("utf-8")
    entries = [json.loads(line) for line in text.splitlines() if line.strip()]
    emit(f"Líneas: {len(entries)}. Por estado: {dict(Counter(e['status'] for e in entries))}\n")

    def brief(e: dict) -> dict:
        return {
            k: e.get(k)
            for k in ("endpoint", "season", "session_key", "status", "record_count", "path")
        } | {"extracted_at": e["extracted_at"], "reason": e.get("reason")}

    empty = [e for e in entries if e["status"] == "EMPTY"]
    zero = [e for e in entries if e["status"] == "SUCCEEDED" and e["record_count"] == 0]
    emit(f"### Líneas EMPTY: {len(empty)}\n")
    table([brief(e) for e in empty], limit=30)
    emit(f"### Líneas SUCCEEDED con record_count 0: {len(zero)}\n")
    table([brief(e) for e in zero], limit=30)

    history: dict[tuple, list[dict]] = defaultdict(list)
    for e in entries:
        history[(e["endpoint"], e["season"], e["session_key"])].append(e)
    reemplazo_vacio = [key for key, lines in history.items() if emptied_after_rows(lines)]
    emit(
        "Pares cuya extracción posterior quedó en 0 filas habiendo tenido filas antes "
        f"(Silver conservaría las viejas): {len(reemplazo_vacio)}\n"
    )
    for key in reemplazo_vacio[:20]:
        emit(f"- {key}")

    emit("### Última extracción: manifiesto frente a Bronze\n")
    expected = {
        (
            e["endpoint"],
            str(e["season"]),
            "" if e["session_key"] is None else str(e["session_key"]),
        ): e
        for e in latest_succeeded(text, BY_KEY)
    }
    outcome: Counter[str] = Counter()
    problems = []
    for name in ENDPOINTS:
        bronze = bronze_latest_files(run, name)
        for (endpoint, season, sk), entry in expected.items():
            if endpoint != name:
                continue
            file = bronze.get((season, sk))
            if entry["path"] is None:
                kind = "manifiesto sin archivo (200 vacío)" + (
                    " pero Bronze tiene filas" if file else ""
                )
            elif file is None:
                kind = "archivo del manifiesto ausente en Bronze"
            elif file == entry["path"]:
                kind = "coincide"
            else:
                kind = "difiere: Bronze toma otro archivo"
            outcome[f"{name}: {kind}"] += 1
            if kind != "coincide":
                problems.append(
                    {
                        "tabla": name,
                        "season": season,
                        "session_key": sk,
                        "caso": kind,
                        "manifiesto": entry["path"],
                        "bronze": file,
                    }
                )
    table([{"caso": k, "pares": v} for k, v in sorted(outcome.items())], limit=60)
    table(problems, limit=15)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--report", type=Path, default=Path("evidence/s4/paso0.md"))
    args = parser.parse_args()

    w = WorkspaceClient(profile=args.profile)
    warehouse = next(iter(w.warehouses.list())).id

    def run(statement: str) -> list[dict]:
        return query(w, warehouse, statement)

    emit("# Paso 0 de S4: Bronze antes de Silver\n")
    section_describe(run)
    section_null_keys(run)
    section_duplicates(run)
    section_sessions(run)
    section_dq(run)
    section_manifest(w, run)

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(REPORT) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
