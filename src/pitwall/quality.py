"""Reporte de calidad de una corrida del job (S6): controles puros y las consultas que los usan.

Cada control es una fila de `pitwall.quality.run_report` (una por control y corrida). La severidad
decide qué pasa:

* **error**: vuelve poco confiable la cifra publicada. La tarea `quality` falla (el job queda
  fallido y avisa por correo) *después* de haber escrito el reporte.
* **warning**: hay algo que mirar y no impide usar la cifra, o no tiene arreglo posible y quedaría
  en rojo todas las semanas. Se informa y no frena.
* **info**: conteos por capa.

Las evaluaciones son funciones puras sobre conteos y texto del manifiesto; lo que lee de Databricks
entra por `run_sql`, una función que ejecuta un texto SQL y devuelve filas como diccionarios. Sin
dependencia de pyspark: los tipos de Silver llegan como parámetros.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pitwall.bronze import ENDPOINTS
from pitwall.expected import BY_PATH, latest_succeeded
from pitwall.gold import RACE_FILTER, GoldTable

ERROR, WARNING, INFO = "error", "warning", "info"
RunSql = Callable[[str], list[dict]]

# [SUPUESTO] Por encima de esta fracción de filas rescatadas (en las últimas extracciones) la tabla
# tiene un esquema distinto del esperado y sus columnas tipadas ya no son confiables. Es el mismo
# 1 % que la tolerancia de cuarentena de Silver; no se midió otro. Por debajo, sólo advertencia.
RESCUED_ERROR_SHARE = 0.01
# El extractor lo escribe en `reason` cuando agota el plazo de reintento de un 404 (SPEC-001 §5).
# Un test lo compara con `ingestion.manifest.EXHAUSTED_REASON`: el notebook no puede importarlo.
EXHAUSTED_REASON = "sin resultados tras el plazo de reintento"

REPORT_DDL = """CREATE TABLE IF NOT EXISTS {table} (
  run_id STRING, run_ts TIMESTAMP, control STRING, layer STRING, scope STRING,
  severity STRING, status STRING, observed STRING, expected STRING, detail STRING)"""
REPORT_COLUMNS = (
    "run_id",
    "run_ts",
    "control",
    "layer",
    "scope",
    "severity",
    "status",
    "observed",
    "expected",
    "detail",
)

Key = tuple[str, int, int | None]  # (endpoint, season, session_key); catálogos: session_key=None


@dataclass(frozen=True)
class Control:
    control: str
    layer: str  # manifest, bronze, silver, gold
    scope: str  # tabla, endpoint o sesión
    severity: str
    ok: bool
    observed: str
    expected: str
    detail: str = ""

    @property
    def status(self) -> str:
        return "ok" if self.ok else "fail"


def failures(controls: Iterable[Control]) -> list[Control]:
    """Los errores: lo que hace fallar la tarea."""
    return [c for c in controls if c.severity == ERROR and not c.ok]


def warnings(controls: Iterable[Control]) -> list[Control]:
    return [c for c in controls if c.severity == WARNING and not c.ok]


def _sample(items: Sequence[object], limit: int = 5) -> str:
    shown = ", ".join(str(i) for i in items[:limit])
    return shown + (f" (+{len(items) - limit} más)" if len(items) > limit else "")


def normalize_path(path: str) -> str:
    """Spark devuelve `dbfs:/Volumes/...`; el manifiesto guarda `/Volumes/...`."""
    return path.removeprefix("dbfs:")


def endpoint_of(path: str) -> str | None:
    found = re.search(r"endpoint=([a-z_]+)/", path)
    return found.group(1) if found else None


# --- consultas ------------------------------------------------------------------------------
EXTRACTION_DIR = "regexp_replace(_source_file, '/[^/]*$', '')"


def latest_rows(table: str, columns: str = "*") -> str:
    """Subconsulta con las filas de la última extracción de cada sesión (el archivo más reciente de
    su directorio), la misma regla con la que Silver elige de qué archivo toma las filas."""
    return f"""(SELECT {columns} FROM (
        SELECT *, rank() OVER (PARTITION BY {EXTRACTION_DIR}
                               ORDER BY _file_modified_at DESC, _source_file DESC) AS _rk
        FROM {table}) WHERE _rk = 1)"""


def files_sql(table: str) -> str:
    """Por archivo de Bronze: filas, filas si es la última extracción y filas rescatadas en ésa."""
    return f"""WITH m AS (
        SELECT _source_file, _rescued_data,
               rank() OVER (PARTITION BY {EXTRACTION_DIR}
                            ORDER BY _file_modified_at DESC, _source_file DESC) AS rk
        FROM {table})
      SELECT _source_file AS f, count(*) AS n, count_if(rk = 1) AS n_latest,
             count_if(rk = 1 AND _rescued_data IS NOT NULL) AS rescued
      FROM m GROUP BY _source_file"""


def destinations_sql(spec: Any, bronze: str, source_of: Mapping[str, str]) -> str:
    """Qué debería haber en Silver y cuarentena, calculado de nuevo desde Bronze con agrupaciones y
    no con las ventanas del pipeline (el cálculo independiente de S4).

    La referencia de DQ-06 es la extracción de Bronze de la tabla de referencia (la clave existe),
    no su Silver: una fila de `drivers` en cuarentena no vuelve huérfanas a sus vueltas.
    `source_of` traduce el nombre Silver de cada referencia al de su tabla de Bronze.
    """
    names = [column.rsplit(" AS ", 1)[-1] for column in spec.columns]
    typed = ", ".join(spec.columns)
    keys = ", ".join(spec.keys)
    present = " AND ".join(f"{k} IS NOT NULL" for k in spec.keys)
    orphan, joins = "FALSE", ""
    for i, ref in enumerate(spec.references):
        cols = ", ".join(ref.columns)
        on = " AND ".join(f"l.{c} = r{i}.{c}" for c in ref.columns)
        side = latest_rows(f"{bronze}.{source_of[ref.table]}")
        joins += f" LEFT JOIN (SELECT DISTINCT {cols} FROM {side}) r{i} ON {on}"
        orphan += f" OR r{i}.{ref.columns[0]} IS NULL"
    ok_keys = ", ".join("ok." + k for k in spec.keys)
    same_key = " AND ".join(f"ok.{k} <=> newest.{k}" for k in spec.keys)
    return f"""WITH l AS (SELECT {typed}, _source_file, _file_modified_at,
                          xxhash64({", ".join(names)}) AS h
                   FROM {latest_rows(f"{bronze}.{spec.source}")}),
             j AS (SELECT l.*, ({orphan}) AS orphan FROM l {joins}),
             ok AS (SELECT * FROM j WHERE {present} AND NOT orphan),
             newest AS (SELECT {keys}, max(struct(_file_modified_at, _source_file)) AS stamp
                        FROM ok GROUP BY {keys}),
             per_key AS (
               SELECT {ok_keys}, count(*) AS n,
                      count_if(struct(ok._file_modified_at, ok._source_file)
                               <=> newest.stamp) AS in_newest,
                      count(DISTINCT CASE WHEN struct(ok._file_modified_at, ok._source_file)
                                               <=> newest.stamp THEN ok.h END) AS variants
               FROM ok JOIN newest ON {same_key} GROUP BY {ok_keys})
        SELECT (SELECT count(*) FROM l) AS latest_rows,
               (SELECT count(*) FROM l WHERE NOT ({present})) AS null_key,
               (SELECT count(*) FROM j WHERE {present} AND orphan) AS orphan,
               (SELECT coalesce(sum(n - in_newest), 0) FROM per_key) AS superseded,
               (SELECT coalesce(sum(in_newest - 1), 0) FROM per_key
                WHERE in_newest > 1 AND variants = 1) AS exact_duplicates,
               (SELECT coalesce(sum(in_newest), 0) FROM per_key
                WHERE variants > 1) AS conflicting"""


def counts_sql(tables: Sequence[str]) -> str:
    """Una fila por tabla con su cantidad de filas."""
    return " UNION ALL ".join(f"SELECT '{t}' AS t, count(*) AS n FROM {t}" for t in tables)


def keys_sql(entries: Sequence[tuple[str, Sequence[str]]]) -> str:
    """Por tabla: grupos de clave repetidos y filas con alguna columna de la clave nula."""
    parts = []
    for table, keys in entries:
        cols = ", ".join(keys)
        nulls = " OR ".join(f"{k} IS NULL" for k in keys)
        parts.append(
            f"SELECT '{table}' AS t, "
            f"(SELECT count(*) FROM (SELECT {cols} FROM {table} GROUP BY {cols} "
            f"HAVING count(*) > 1)) AS duplicates, "
            f"(SELECT count(*) FROM {table} WHERE {nulls}) AS nulls"
        )
    return " UNION ALL ".join(parts)


def quarantine_rules_sql(tables: Sequence[str]) -> str:
    """Filas en cuarentena por tabla y regla; una que falla varias cuenta en cada una."""
    return " UNION ALL ".join(
        f"SELECT '{t}' AS t, rule, count(*) AS n FROM {t} "
        f"LATERAL VIEW explode(_failed_rules) x AS rule GROUP BY rule"
        for t in tables
    )


def eligible_races_sql(silver: str) -> str:
    """Las carreras que Gold usa: las mismas condiciones que sus SQL (`gold.RACE_FILTER`)."""
    return f"SELECT session_key FROM {silver}.sessions WHERE {' AND '.join(RACE_FILTER)}"


def reconciliation_sql(silver: str, gold: str) -> str:
    """Una fila con lo que Silver tiene y Gold debería tener, sobre las carreras elegibles."""
    return f"""
WITH races AS ({eligible_races_sql(silver)}),
stops AS (SELECT session_key, driver_number, lap_number FROM {silver}.pit_stops
          WHERE session_key IN (SELECT session_key FROM races)),
fct AS (SELECT session_key, driver_number, lap_number, count(*) AS n
        FROM {gold}.fct_pit_loss GROUP BY session_key, driver_number, lap_number),
laps AS (SELECT DISTINCT session_key FROM {silver}.laps),
clean AS (SELECT DISTINCT session_key FROM {gold}.fct_clean_laps)
SELECT
  (SELECT count(*) FROM stops) AS stops,
  (SELECT count(*) FROM stops s LEFT JOIN fct f ON f.session_key = s.session_key
     AND f.driver_number = s.driver_number AND f.lap_number = s.lap_number
   WHERE f.n IS NULL) AS stops_missing,
  (SELECT count(*) FROM stops s JOIN fct f ON f.session_key = s.session_key
     AND f.driver_number = s.driver_number AND f.lap_number = s.lap_number
   WHERE f.n > 1) AS stops_repeated,
  (SELECT count(*) FROM races) AS races,
  (SELECT count(*) FROM races r
   WHERE NOT EXISTS (SELECT 1 FROM {gold}.pit_loss_coverage c
                     WHERE c.session_key = r.session_key)) AS races_without_coverage,
  (SELECT count(*) FROM races r JOIN laps l ON l.session_key = r.session_key) AS races_with_laps,
  (SELECT count(*) FROM races r JOIN laps l ON l.session_key = r.session_key
   WHERE NOT EXISTS (SELECT 1 FROM clean c WHERE c.session_key = r.session_key))
     AS races_without_clean_laps"""


def clean_laps_sql(silver: str, gold: str) -> str:
    """Por carrera elegible: vueltas en Silver y vueltas que quedaron limpias en Gold."""
    return f"""
WITH races AS ({eligible_races_sql(silver)}),
s AS (SELECT session_key, count(*) AS n FROM {silver}.laps GROUP BY session_key),
c AS (SELECT session_key, count(*) AS n FROM {gold}.fct_clean_laps GROUP BY session_key)
SELECT r.session_key, coalesce(s.n, 0) AS silver_laps, coalesce(c.n, 0) AS clean_laps
FROM races r LEFT JOIN s ON s.session_key = r.session_key
LEFT JOIN c ON c.session_key = r.session_key"""


def expectations_sql(entries: Sequence[tuple[str, str, str]]) -> str:
    """(tabla, nombre de la expectativa, restricción): cuántas filas no la cumplen. Una restricción
    que da nulo cuenta como incumplida, igual que en el registro de eventos del pipeline."""
    return " UNION ALL ".join(
        f"SELECT '{table}' AS t, '{name}' AS expectation, "
        f"count_if(NOT coalesce({constraint}, false)) AS failed, count(*) AS total FROM {table}"
        for table, name, constraint in entries
    )


def silver_rows_sql(table: str, keys: Sequence[Key], by_year: bool) -> str:
    """Filas de Silver de cada sesión (o de cada temporada, en los catálogos) pedida."""
    if by_year:
        wanted = ", ".join(sorted({str(season) for _, season, _ in keys}))
        return f"SELECT year AS k, count(*) AS n FROM {table} WHERE year IN ({wanted}) GROUP BY 1"
    wanted = ", ".join(sorted({str(session) for _, _, session in keys}))
    return (
        f"SELECT session_key AS k, count(*) AS n FROM {table} "
        f"WHERE session_key IN ({wanted}) GROUP BY 1"
    )


# --- manifiesto ---------------------------------------------------------------------------------
def _history(manifest: str) -> dict[Key, list[dict]]:
    history: dict[Key, list[dict]] = defaultdict(list)
    for line in manifest.splitlines():
        if line.strip():
            entry = json.loads(line)
            history[(entry["endpoint"], entry["season"], entry["session_key"])].append(entry)
    return history


def emptied_keys(manifest: str) -> list[Key]:
    """Pares cuya última extracción no trajo filas (200 con lista vacía, o 404 sin resultados)
    habiendo tenido filas antes. Una extracción vacía no deja archivo, así que Silver no la ve y
    conserva las filas viejas (límite de SPEC-003 §7)."""
    found = []
    for key, lines in _history(manifest).items():
        last = lines[-1]
        empty_now = last["status"] == "EMPTY" or (
            last["status"] == "SUCCEEDED" and last["record_count"] == 0
        )
        had_rows = any(
            line["status"] == "SUCCEEDED" and line["record_count"] > 0 for line in lines[:-1]
        )
        if empty_now and had_rows:
            found.append(key)
    return sorted(found, key=lambda k: (k[0], k[1], k[2] or 0))


def pair_states(manifest: str) -> dict[str, list[Key]]:
    """Pares cuya última línea es FAILED (transitorio o por plazo agotado) o EMPTY."""
    states: dict[str, list[Key]] = {"failed": [], "exhausted": [], "empty": []}
    for key, lines in _history(manifest).items():
        last = lines[-1]
        if last["status"] == "FAILED":
            states["exhausted" if last.get("reason") == EXHAUSTED_REASON else "failed"].append(key)
        elif last["status"] == "EMPTY":
            states["empty"].append(key)
    return {
        name: sorted(keys, key=lambda k: (k[0], k[1], k[2] or 0)) for name, keys in states.items()
    }


def _label(key: Key) -> str:
    endpoint, season, session = key
    return f"{endpoint}/{season}" + (f"/session_key={session}" if session is not None else "")


# --- controles ----------------------------------------------------------------------------------
def bronze_vs_manifest(
    manifest: str, file_rows: Mapping[str, int], newest_files: set[str]
) -> list[Control]:
    """Bronze frente al manifiesto, por endpoint.

    Error: un archivo del manifiesto con filas distintas de su `record_count`, y un archivo que no
    está en el manifiesto pero es la última extracción de su sesión (Silver lo está usando).
    Advertencia: los demás archivos fuera del manifiesto (huérfanos reemplazados por uno posterior).
    """
    expected = {e["path"]: e for e in latest_succeeded(manifest, BY_PATH)}
    controls = []
    for endpoint in ENDPOINTS:
        mine = {p: e for p, e in expected.items() if e["endpoint"] == endpoint}
        wrong = sorted(p for p, e in mine.items() if file_rows.get(p, 0) != e["record_count"])
        observed = sum(file_rows.get(p, 0) for p in mine)
        controls.append(
            Control(
                "bronze_igual_al_manifiesto",
                "bronze",
                endpoint,
                ERROR,
                not wrong,
                str(observed),
                str(sum(e["record_count"] for e in mine.values())),
                f"{len(wrong)} archivos con otras filas: {_sample(wrong)}" if wrong else "",
            )
        )
        orphans = sorted(p for p in file_rows if endpoint_of(p) == endpoint and p not in expected)
        used = [p for p in orphans if p in newest_files]
        rest = [p for p in orphans if p not in newest_files]
        controls.append(
            Control(
                "huerfano_usado_por_silver",
                "bronze",
                endpoint,
                ERROR,
                not used,
                str(len(used)),
                "0",
                f"archivos: {_sample(used)}" if used else "",
            )
        )
        controls.append(
            Control(
                "huerfano_sin_uso",
                "bronze",
                endpoint,
                WARNING,
                not rest,
                str(len(rest)),
                "0",
                f"archivos: {_sample(rest)}" if rest else "",
            )
        )
    return controls


def rescued_data(rows: Mapping[str, tuple[int, int]]) -> list[Control]:
    """`_rescued_data` en la última extracción de cada endpoint: {endpoint: (rescatadas, filas)}."""
    controls = []
    for endpoint, (rescued, total) in sorted(rows.items()):
        share = rescued / total if total else 0.0
        detail = f"{rescued} de {total} filas ({share:.2%})"
        controls.append(
            Control(
                "datos_rescatados_sobre_1pct",
                "bronze",
                endpoint,
                ERROR,
                share <= RESCUED_ERROR_SHARE,
                f"{share:.2%}",
                f"<= {RESCUED_ERROR_SHARE:.0%}",
                detail,
            )
        )
        controls.append(
            Control(
                "datos_rescatados",
                "bronze",
                endpoint,
                WARNING,
                rescued == 0,
                str(rescued),
                "0",
                detail if rescued else "",
            )
        )
    return controls


def silver_destinations(report: Mapping[str, Mapping[str, int]]) -> list[Control]:
    """Bronze = descartes + Silver + cuarentena, y Silver y cuarentena iguales al cálculo
    independiente. `report[tabla]` trae `bronze`, `silver`, `quarantine` y lo que dan
    `destinations_sql` (`latest_rows`, `null_key`, `orphan`, `superseded`, `exact_duplicates`,
    `conflicting`). Los descartes son las filas de extracciones reemplazadas, las que otro archivo
    posterior reemplaza por clave y las copias idénticas."""
    controls = []
    for table, t in sorted(report.items()):
        replaced = t["bronze"] - t["latest_rows"]
        discards = replaced + t["superseded"] + t["exact_duplicates"]
        total = discards + t["silver"] + t["quarantine"]
        controls.append(
            Control(
                "bronze_igual_a_silver_mas_cuarentena_mas_descartes",
                "silver",
                table,
                ERROR,
                total == t["bronze"],
                str(total),
                str(t["bronze"]),
                f"Silver {t['silver']} + cuarentena {t['quarantine']} + descartes {discards} "
                f"({replaced} de extracciones reemplazadas, {t['superseded']} por clave, "
                f"{t['exact_duplicates']} copias idénticas)",
            )
        )
        expected_quarantine = t["null_key"] + t["orphan"] + t["conflicting"]
        expected_silver = (
            t["latest_rows"] - expected_quarantine - t["superseded"] - t["exact_duplicates"]
        )
        same = t["quarantine"] == expected_quarantine and t["silver"] == expected_silver
        controls.append(
            Control(
                "silver_y_cuarentena_iguales_al_calculo_independiente",
                "silver",
                table,
                ERROR,
                same,
                f"Silver {t['silver']}, cuarentena {t['quarantine']}",
                f"Silver {expected_silver}, cuarentena {expected_quarantine}",
            )
        )
    return controls


def unique_keys(layer: str, rows: Mapping[str, tuple[int, int]]) -> list[Control]:
    """Claves repetidas o nulas: {tabla: (grupos repetidos, filas con clave nula)}."""
    return [
        Control(
            "claves_unicas_y_no_nulas",
            layer,
            table,
            ERROR,
            duplicates == 0 and nulls == 0,
            f"{duplicates} repetidas, {nulls} nulas",
            "0 repetidas, 0 nulas",
        )
        for table, (duplicates, nulls) in sorted(rows.items())
    ]


def expectations(rows: Sequence[Mapping[str, Any]]) -> list[Control]:
    """DQ-03, 04, 05 y 07: advertencias; cuentan, no frenan."""
    return [
        Control(
            row["expectation"],
            "silver",
            row["t"],
            WARNING,
            int(row["failed"]) == 0,
            str(int(row["failed"])),
            "0",
            f"{int(row['failed'])} de {int(row['total'])} filas no la cumplen",
        )
        for row in rows
    ]


def manifest_pairs(manifest: str) -> list[Control]:
    states = pair_states(manifest)
    labels = {
        "failed": ("pares_failed_transitorios", "FAILED con la última línea sin plazo agotado"),
        "exhausted": ("pares_failed_por_plazo_agotado", "FAILED por plazo de reintento agotado"),
        "empty": ("pares_empty_pendientes", "EMPTY dentro de su plazo de reintento"),
    }
    controls = []
    for name, (control, text) in labels.items():
        keys = states[name]
        controls.append(
            Control(
                control,
                "manifest",
                "todos",
                WARNING,
                not keys,
                str(len(keys)),
                "0",
                f"{text}: {_sample([_label(k) for k in keys])}" if keys else "",
            )
        )
    return controls


def empty_reextractions(
    manifest: str, silver_rows: Mapping[Key, int], missing: Iterable[Key] = ()
) -> list[Control]:
    """Re-extracción vacía con filas viejas en Silver, una advertencia por sesión.

    `silver_rows` trae las filas de Silver de cada par de `emptied_keys`; `missing` son los pares
    que no se pudieron mirar (tabla desconocida): se informan y no se dan por buenos.
    """
    controls = [
        Control(
            "reextraccion_vacia_con_filas_viejas",
            "silver",
            _label(key),
            WARNING,
            silver_rows.get(key, 0) == 0,
            str(silver_rows.get(key, 0)),
            "0",
            "la última extracción no trajo filas y Silver conserva las de la anterior",
        )
        for key in emptied_keys(manifest)
    ]
    controls += [
        Control(
            "reextraccion_vacia_con_filas_viejas",
            "silver",
            _label(key),
            WARNING,
            False,
            "sin verificar",
            "0",
            "no se pudo mirar Silver para este par",
        )
        for key in missing
    ]
    if not controls:
        controls.append(
            Control(
                "reextraccion_vacia_con_filas_viejas", "silver", "todas", WARNING, True, "0", "0"
            )
        )
    return controls


def quarantine_rows(tables: Sequence[str], rows: Sequence[Mapping[str, Any]]) -> list[Control]:
    """Cuarentena: advertencia por cada (tabla, regla) con al menos una fila. Silver sólo se frena
    por encima de su tolerancia (1 %); por debajo, estas filas quedan fuera de Gold sin aviso.
    `rows` son las filas de `quarantine_rules_sql`; una tabla sin filas da un control en verde."""
    by_table: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for row in rows:
        by_table[row["t"]].append((row["rule"], int(row["n"])))
    controls = []
    for table in tables:
        found = sorted(by_table.get(table, []))
        if not found:
            controls.append(
                Control("cuarentena_con_filas", "silver", table, WARNING, True, "0", "0")
            )
        controls += [
            Control(
                "cuarentena_con_filas",
                "silver",
                f"{table}/{rule}",
                WARNING,
                False,
                str(n),
                "0",
                f"{n} filas de {table} en cuarentena por la regla {rule}",
            )
            for rule, n in found
        ]
    return controls


def silver_to_gold(row: Mapping[str, Any]) -> list[Control]:
    """Silver contra Gold sobre las carreras terminadas y no canceladas: tres errores. Si una
    parada, una carrera o las vueltas de una carrera se pierden entre las capas, la cifra de Gold
    está calculada sobre menos datos de los que hay y nada más lo avisa. `row` es la fila de
    `reconciliation_sql`. No se comparan totales de vueltas: `fct_clean_laps` descarta a
    propósito."""
    missing, repeated = int(row["stops_missing"]), int(row["stops_repeated"])
    no_coverage = int(row["races_without_coverage"])
    no_clean = int(row["races_without_clean_laps"])
    return [
        Control(
            "paradas_de_silver_una_vez_en_gold",
            "gold",
            "fct_pit_loss",
            ERROR,
            missing == 0 and repeated == 0,
            f"{missing} sin fila, {repeated} repetidas",
            "0 sin fila, 0 repetidas",
            f"{int(row['stops'])} paradas de Silver en carreras terminadas",
        ),
        Control(
            "carreras_en_la_cobertura",
            "gold",
            "pit_loss_coverage",
            ERROR,
            no_coverage == 0,
            f"{no_coverage} ausentes",
            "0 ausentes",
            f"{int(row['races'])} carreras terminadas",
        ),
        Control(
            "carreras_con_vueltas_limpias",
            "gold",
            "fct_clean_laps",
            ERROR,
            no_clean == 0,
            f"{no_clean} sin vueltas",
            "0 sin vueltas",
            f"{int(row['races_with_laps'])} carreras terminadas con vueltas en Silver",
        ),
    ]


def clean_lap_share(rows: Sequence[Mapping[str, Any]]) -> list[Control]:
    """Porcentaje de las vueltas de Silver que quedan como limpias, por carrera. Es un dato, no un
    control: `fct_clean_laps` descarta vueltas a propósito (boxes, banderas, neutralizaciones...)
    y no hay un umbral que separe lo normal de lo raro."""
    controls = []
    for row in sorted(rows, key=lambda r: int(r["session_key"])):
        total, clean = int(row["silver_laps"]), int(row["clean_laps"])
        controls.append(
            Control(
                "vueltas_limpias_pct",
                "gold",
                f"session_key={int(row['session_key'])}",
                INFO,
                True,
                f"{100 * clean / total:.1f}" if total else "sin vueltas",
                "",
                f"{clean} de {total} vueltas de Silver",
            )
        )
    return controls


def gold_counts(current: Mapping[str, int], previous: Mapping[str, int] | None) -> list[Control]:
    """Filas de cada tabla de Gold (info) y una advertencia si una tiene menos que en la corrida
    anterior. Las de Gold crecen con los datos: una baja casi siempre viene de aguas arriba.

    Es un aviso de cambio, no un estado: avisa **una sola vez**. La corrida siguiente compara contra
    el valor ya bajo y vuelve a verde aunque la causa siga. Lo que sí cae todas las veces es la
    reconciliación con Silver (`silver_to_gold`)."""
    controls = []
    for table, rows in sorted(current.items()):
        controls.append(Control("filas", "gold", table, INFO, True, str(rows), ""))
        before = (previous or {}).get(table)
        controls.append(
            Control(
                "gold_sin_caida_de_filas",
                "gold",
                table,
                WARNING,
                before is None or rows >= before,
                str(rows),
                f">= {before}" if before is not None else "sin corrida anterior",
                "Baja respecto de la corrida anterior; avisa una sola vez."
                if before is not None and rows < before
                else "",
            )
        )
    return controls


def layer_counts(layer: str, rows: Mapping[str, int], control: str = "filas") -> list[Control]:
    return [
        Control(control, layer, table, INFO, True, str(n), "") for table, n in sorted(rows.items())
    ]


# --- armado -------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Layout:
    """Nombres de esquema (con el catálogo) y de la tabla del reporte."""

    bronze: str = "pitwall.bronze"
    silver: str = "pitwall.silver"
    gold: str = "pitwall.gold"
    report: str = "pitwall.quality.run_report"


def collect(
    run_sql: RunSql,
    manifest: str,
    specs: Sequence[Any],
    gold_tables: Sequence[GoldTable],
    layout: Layout = Layout(),  # noqa: B008 (inmutable)
    previous_gold: Mapping[str, int] | None = None,
    expectation_rules: Sequence[tuple[str, str, str]] = (),
) -> list[Control]:
    """Ejecuta las consultas y devuelve todos los controles de la corrida.

    `specs` son los `TableSpec` de Silver y `expectation_rules` las advertencias a medir como
    (tabla Silver, nombre, restricción), incluido DQ-07 sobre `dq_pit_coverage`.
    """
    b, s, g = layout.bronze, layout.silver, layout.gold
    source_of = {spec.name: spec.source for spec in specs}
    controls: list[Control] = [c for c in manifest_pairs(manifest)]

    # Bronze: archivos, última extracción y datos rescatados, una consulta por endpoint.
    file_rows: dict[str, int] = {}
    newest: set[str] = set()
    rescued: dict[str, tuple[int, int]] = {}
    bronze_rows: dict[str, int] = {}
    for endpoint in ENDPOINTS:
        rows = run_sql(files_sql(f"{b}.{endpoint}"))
        for row in rows:
            path = normalize_path(row["f"])
            file_rows[path] = int(row["n"])
            if int(row["n_latest"]):
                newest.add(path)
        bronze_rows[endpoint] = sum(int(r["n"]) for r in rows)
        rescued[endpoint] = (
            sum(int(r["rescued"]) for r in rows),
            sum(int(r["n_latest"]) for r in rows),
        )
    controls += bronze_vs_manifest(manifest, file_rows, newest)
    controls += rescued_data(rescued)
    controls += layer_counts("bronze", bronze_rows)

    # Silver: destinos de cada fila de Bronze, comparados con el cálculo independiente.
    silver_n = {r["t"]: int(r["n"]) for r in run_sql(counts_sql([f"{s}.{x.name}" for x in specs]))}
    quarantine_n = {
        r["t"]: int(r["n"])
        for r in run_sql(counts_sql([f"{s}.{x.name}_quarantine" for x in specs]))
    }
    report = {}
    for spec in specs:
        destinations = {
            k: int(v) for k, v in run_sql(destinations_sql(spec, b, source_of))[0].items()
        }
        report[spec.name] = {
            "bronze": bronze_rows[spec.source],
            "silver": silver_n[f"{s}.{spec.name}"],
            "quarantine": quarantine_n[f"{s}.{spec.name}_quarantine"],
            **destinations,
        }
    controls += silver_destinations(report)
    controls += layer_counts("silver", {k: v["silver"] for k, v in report.items()})
    controls += layer_counts(
        "silver", {k: v["quarantine"] for k, v in report.items()}, "filas_en_cuarentena"
    )
    quarantined = [
        f"{s}.{x.name}_quarantine" for x in specs if quarantine_n[f"{s}.{x.name}_quarantine"]
    ]
    rule_rows = run_sql(quarantine_rules_sql(quarantined)) if quarantined else []
    controls += quarantine_rows(
        [x.name for x in specs],
        [{**r, "t": r["t"].removeprefix(f"{s}.").removesuffix("_quarantine")} for r in rule_rows],
    )
    keys = run_sql(keys_sql([(f"{s}.{x.name}", x.keys) for x in specs]))
    controls += unique_keys(
        "silver",
        {r["t"].removeprefix(f"{s}."): (int(r["duplicates"]), int(r["nulls"])) for r in keys},
    )
    if expectation_rules:
        measured = run_sql(expectations_sql(expectation_rules))
        controls += expectations([{**r, "t": r["t"].removeprefix(f"{s}.")} for r in measured])

    # Una re-extracción vacía no deja archivo: se mira la sesión en Silver.
    silver_rows: dict[Key, int] = {}
    missing: list[Key] = []
    silver_of = {spec.source: spec.name for spec in specs}
    for endpoint, wanted in _group_by_endpoint(emptied_keys(manifest)).items():
        if endpoint not in silver_of:
            missing += wanted
            continue
        by_year = wanted[0][2] is None
        found = {
            int(r["k"]): int(r["n"])
            for r in run_sql(silver_rows_sql(f"{s}.{silver_of[endpoint]}", wanted, by_year))
        }
        for key in wanted:
            silver_rows[key] = found.get(key[1] if by_year else key[2], 0)
    controls += empty_reextractions(manifest, silver_rows, missing)

    # Gold: claves y filas frente a la corrida anterior.
    gold_keys = run_sql(keys_sql([(f"{g}.{t.name}", t.keys) for t in gold_tables]))
    controls += unique_keys(
        "gold",
        {r["t"].removeprefix(f"{g}."): (int(r["duplicates"]), int(r["nulls"])) for r in gold_keys},
    )
    gold_n = {
        r["t"].removeprefix(f"{g}."): int(r["n"])
        for r in run_sql(counts_sql([f"{g}.{t.name}" for t in gold_tables]))
    }
    controls += gold_counts(gold_n, previous_gold)
    controls += silver_to_gold(run_sql(reconciliation_sql(s, g))[0])
    controls += clean_lap_share(run_sql(clean_laps_sql(s, g)))
    return controls


def _group_by_endpoint(keys: Iterable[Key]) -> dict[str, list[Key]]:
    grouped: dict[str, list[Key]] = defaultdict(list)
    for key in keys:
        grouped[key[0]].append(key)
    return dict(grouped)


def previous_gold_sql(report: str, run_id: str) -> str:
    """Filas de cada tabla de Gold en la corrida anterior del reporte: la última que no es
    `run_id`. Un repair run repite el `run_id`; sin excluirlo, la "anterior" sería esta misma."""
    me = _literal(run_id)
    return f"""SELECT scope, observed FROM {report}
               WHERE layer = 'gold' AND control = 'filas'
                 AND run_id = (SELECT run_id FROM {report} WHERE run_id <> {me}
                               GROUP BY run_id ORDER BY max(run_ts) DESC LIMIT 1)"""


def delete_run_sql(report: str, run_id: str) -> str:
    """Borra las filas de una corrida antes de insertarlas de nuevo. Un repair run conserva el
    `run_id`: sin esto, el reporte tendría dos veces cada control de esa corrida."""
    return f"DELETE FROM {report} WHERE run_id = {_literal(run_id)}"


# --- salida -------------------------------------------------------------------------------------
def _literal(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def insert_sql(report: str, run_id: str, run_ts: datetime, controls: Sequence[Control]) -> str:
    """`INSERT` de todas las filas de la corrida, en una sola sentencia."""
    stamp = f"TIMESTAMP '{run_ts:%Y-%m-%d %H:%M:%S}+00:00'"
    values = ", ".join(
        "("
        + ", ".join(
            [
                _literal(run_id),
                stamp,
                *(
                    _literal(v)
                    for v in (
                        c.control,
                        c.layer,
                        c.scope,
                        c.severity,
                        c.status,
                        c.observed,
                        c.expected,
                        c.detail,
                    )
                ),
            ]
        )
        + ")"
        for c in controls
    )
    return f"INSERT INTO {report} ({', '.join(REPORT_COLUMNS)}) VALUES {values}"


def summary(controls: Sequence[Control]) -> str:
    """Texto para la salida de la tarea: errores, advertencias y cuántos controles pasaron."""
    bad, warn = failures(controls), warnings(controls)
    lines = [f"{len(controls)} controles: {len(bad)} errores, {len(warn)} advertencias"]
    lines += [
        f"ERROR       {c.layer}/{c.scope} {c.control}: {c.observed} "
        f"(esperado {c.expected}) {c.detail}"
        for c in bad
    ]
    lines += [f"ADVERTENCIA {c.layer}/{c.scope} {c.control}: {c.observed} {c.detail}" for c in warn]
    return "\n".join(lines)
