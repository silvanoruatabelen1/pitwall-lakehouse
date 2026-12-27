"""Gold: el SQL vive en `sql/gold/`; acá sólo el orden, las claves y cómo leerlo.

Cada archivo es una sola sentencia `CREATE OR REPLACE TABLE pitwall.gold.<tabla> AS ...` (recálculo
completo, SPEC-003 §7). Los archivos se numeran por dependencia: uno lee tablas de Gold que los
anteriores ya crearon. Quien los ejecuta (el runner de S5 o la tarea `gold` del job, vía
`run_all`) sólo tiene que correrlos en orden. Una tabla nueva es un archivo nuevo en `sql/gold/` y
una línea en `TABLES`; el job no cambia (un test falla si los dos no coinciden).

El recálculo no es atómico entre tablas: si una sentencia falla, las anteriores ya quedaron
reemplazadas y las siguientes conservan su estado anterior.

`to_local` adapta el mismo texto para Spark local, donde no hay Unity Catalog: cada tabla pasa a
ser una vista temporal. No toca la lógica, sólo los nombres.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

GOLD_DIR = Path(__file__).resolve().parents[2] / "sql" / "gold"
SILVER, GOLD = "pitwall.silver", "pitwall.gold"

# Qué carreras entran a Gold: las que ya terminaron y no se cancelaron. Cada SQL que lee
# `silver.sessions` lo repite (un archivo SQL no puede importar nada) y un test verifica que cada
# fragmento esté en cada uno; el reporte de calidad arma desde acá las mismas carreras para
# comparar Silver con Gold sobre el mismo universo.
RACE_FILTER = (
    "session_name = 'Race'",
    "NOT coalesce(is_cancelled, false)",
    "date_end <= current_timestamp()",
)


@dataclass(frozen=True)
class GoldTable:
    name: str
    keys: tuple[str, ...]  # clave natural: no puede repetirse ni ser nula
    file: str

    @property
    def path(self) -> Path:
        return GOLD_DIR / self.file


TABLES: tuple[GoldTable, ...] = (
    GoldTable("model_params", ("name",), "00_model_params.sql"),
    GoldTable("dim_circuit", ("circuit_key",), "01_dim_circuit.sql"),
    GoldTable(
        "race_control_periods",
        ("session_key", "period_type", "start_ts"),
        "02_race_control_periods.sql",
    ),
    GoldTable(
        "fct_clean_laps", ("session_key", "driver_number", "lap_number"), "03_fct_clean_laps.sql"
    ),
    GoldTable(
        "fct_pit_loss", ("session_key", "driver_number", "lap_number"), "04_fct_pit_loss.sql"
    ),
    GoldTable("agg_pit_loss", ("circuit_key",), "05_agg_pit_loss.sql"),
    GoldTable("pit_loss_coverage", ("session_key",), "06_pit_loss_coverage.sql"),
    GoldTable("agg_degradation", ("compound", "circuit_key", "season"), "07_agg_degradation.sql"),
)
BY_NAME = {t.name: t for t in TABLES}

_CREATE = re.compile(r"CREATE\s+OR\s+REPLACE\s+TABLE\s+pitwall\.gold\.(\w+)\s+AS", re.IGNORECASE)


def read_sql(table: GoldTable) -> str:
    """El texto del archivo, sin tocar."""
    return table.path.read_text(encoding="utf-8")


def statement(table: GoldTable) -> str:
    """La sentencia lista para ejecutar: el archivo sin comentarios de línea ni `;` final.

    Sólo saca las líneas que son enteramente un comentario `--`; un comentario al final de una
    línea de código se queda y es válido en SQL.
    """
    lines = [ln for ln in read_sql(table).splitlines() if not ln.lstrip().startswith("--")]
    return "\n".join(lines).strip().rstrip(";").strip()


def to_local(sql: str) -> str:
    """El mismo SQL para Spark local: `pitwall.silver.x` -> `silver_x`, `pitwall.gold.x` -> `gold_x`
    y `CREATE OR REPLACE TABLE` -> `CREATE OR REPLACE TEMPORARY VIEW`."""
    sql = _CREATE.sub(lambda m: f"CREATE OR REPLACE TEMPORARY VIEW gold_{m.group(1)} AS", sql)
    sql = re.sub(rf"{re.escape(SILVER)}\.(\w+)", r"silver_\1", sql)
    return re.sub(rf"{re.escape(GOLD)}\.(\w+)", r"gold_\1", sql)


# Prueba de falla del job (SPEC-002 CA-03): una consulta a una tabla que no existe falla con un
# error real de Spark y se ejecuta *antes* de cualquier `CREATE OR REPLACE`: Gold no cambia.
INJECTED_FAILURE_SQL = "SELECT * FROM pitwall.gold.tabla_inyectada_que_no_existe"
INJECTABLE = ("", "gold")


def run_all(
    sql: Callable[[str], object],
    inject_failure: str = "",
    tables: tuple[GoldTable, ...] = TABLES,
    clock: Callable[[], float] = time.monotonic,
) -> list[dict]:
    """Ejecuta las sentencias de Gold en el orden de `tables` y devuelve el tiempo de cada una.

    `sql` es quien ejecuta el texto (en el job, `spark.sql`). Una sentencia que falla corta la
    corrida: las siguientes no se ejecutan, porque leen lo que la anterior debía dejar.
    `inject_failure="gold"` hace fallar la corrida antes de la primera; cualquier otro valor
    distinto de vacío es un error, para que un typo no dé por probada una falla que no ocurrió.
    """
    if inject_failure not in INJECTABLE:
        raise ValueError(f"inject_failure={inject_failure!r}: los valores válidos son {INJECTABLE}")
    if inject_failure == "gold":
        sql(INJECTED_FAILURE_SQL)
    results = []
    for table in tables:
        started = clock()
        sql(statement(table))
        results.append({"table": table.name, "seconds": round(clock() - started, 1)})
    return results
