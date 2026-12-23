"""Gold: el SQL vive en `sql/gold/`; acá sólo el orden, las claves y cómo leerlo.

Cada archivo es una sola sentencia `CREATE OR REPLACE TABLE pitwall.gold.<tabla> AS ...` (recálculo
completo, SPEC-003 §7). Los archivos se numeran por dependencia: uno lee tablas de Gold que los
anteriores ya crearon. Quien los ejecuta (el runner de S5 o, en S6, una tarea del job) sólo tiene
que correrlos en orden.

`to_local` adapta el mismo texto para Spark local, donde no hay Unity Catalog: cada tabla pasa a
ser una vista temporal. No toca la lógica, sólo los nombres.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

GOLD_DIR = Path(__file__).resolve().parents[2] / "sql" / "gold"
SILVER, GOLD = "pitwall.silver", "pitwall.gold"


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
