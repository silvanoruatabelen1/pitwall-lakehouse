"""Datos sintéticos de Bronze para probar Silver con Spark local."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from pyspark.sql import DataFrame, SparkSession

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
CATALOGS = ("meetings", "sessions")
LINEAGE_DDL = "season INT, _rescued_data STRING, _source_file STRING, _ingested_at TIMESTAMP, "
LINEAGE_DDL += "_file_modified_at TIMESTAMP"

# Columnas de cada tabla de Bronze con los tipos que midió el Paso 0 de S4 (DESCRIBE).
BRONZE_DDL = {
    "meetings": "circuit_image STRING, circuit_info_url STRING, circuit_key BIGINT, "
    "circuit_short_name STRING, circuit_type STRING, country_code STRING, country_flag STRING, "
    "country_key BIGINT, country_name STRING, date_end STRING, date_start STRING, "
    "gmt_offset STRING, is_cancelled BOOLEAN, location STRING, meeting_key BIGINT, "
    "meeting_name STRING, meeting_official_name STRING, year BIGINT",
    "sessions": "circuit_key BIGINT, circuit_short_name STRING, country_code STRING, "
    "country_key BIGINT, country_name STRING, date_end STRING, date_start STRING, "
    "gmt_offset STRING, is_cancelled BOOLEAN, location STRING, meeting_key BIGINT, "
    "session_key BIGINT, session_name STRING, session_type STRING, year BIGINT",
    "drivers": "broadcast_name STRING, country_code STRING, driver_number BIGINT, "
    "first_name STRING, full_name STRING, headshot_url STRING, last_name STRING, "
    "meeting_key BIGINT, name_acronym STRING, session_key BIGINT, team_colour STRING, "
    "team_name STRING",
    "laps": "date_start STRING, driver_number BIGINT, duration_sector_1 DOUBLE, "
    "duration_sector_2 DOUBLE, duration_sector_3 DOUBLE, i1_speed BIGINT, i2_speed BIGINT, "
    "is_pit_out_lap BOOLEAN, lap_duration DOUBLE, lap_number BIGINT, meeting_key BIGINT, "
    "segments_sector_1 ARRAY<BIGINT>, segments_sector_2 ARRAY<BIGINT>, "
    "segments_sector_3 ARRAY<BIGINT>, session_key BIGINT, st_speed BIGINT",
    "stints": "compound STRING, driver_number BIGINT, lap_end BIGINT, lap_start BIGINT, "
    "meeting_key BIGINT, session_key BIGINT, stint_number BIGINT, tyre_age_at_start BIGINT",
    "pit": "date STRING, driver_number BIGINT, lane_duration DOUBLE, lap_number BIGINT, "
    "meeting_key BIGINT, pit_duration DOUBLE, session_key BIGINT, stop_duration DOUBLE",
    "race_control": "category STRING, date STRING, driver_number BIGINT, flag STRING, "
    "lap_number BIGINT, meeting_key BIGINT, message STRING, qualifying_phase STRING, "
    "scope STRING, sector BIGINT, session_key BIGINT",
    "weather": "air_temperature DOUBLE, date STRING, humidity DOUBLE, meeting_key BIGINT, "
    "pressure DOUBLE, rainfall BIGINT, session_key BIGINT, track_temperature DOUBLE, "
    "wind_direction BIGINT, wind_speed DOUBLE",
}


def landing_path(endpoint: str, season: int, session_key: int | None, run: str) -> str:
    partition = f"endpoint={endpoint}/season={season}"
    if endpoint not in CATALOGS and session_key is not None:
        partition += f"/session_key={session_key}"
    return f"/Volumes/pitwall/raw/landing/openf1/{partition}/part-{run}.json.gz"


def bronze(spark: SparkSession, endpoint: str, *records: dict) -> DataFrame:
    """Una tabla de Bronze con las filas dadas. Claves especiales de cada registro:

    ``_run`` (nombre del archivo; el instante de modificación crece con su número, `r2` es más
    reciente que `r1`), ``_mtime`` (para forzar un instante), ``_ingested`` (hora de carga: una
    recarga de Bronze la cambia) y ``_path_session`` (el session_key de la ruta, que por defecto
    es el del contenido).
    """
    ddl = f"{BRONZE_DDL[endpoint]}, {LINEAGE_DDL}"
    columns = [part.split()[0] for part in _split_ddl(ddl)]
    rows = []
    for record in records:
        data = dict(record)
        run = data.pop("_run", "r1")
        path_session = data.pop("_path_session", data.get("session_key"))
        hours = int("".join(ch for ch in run if ch.isdigit()) or 0)
        data.setdefault("season", 2024)
        data["_source_file"] = landing_path(endpoint, data["season"], path_session, run)
        data["_file_modified_at"] = data.pop("_mtime", T0 + timedelta(hours=hours))
        data["_ingested_at"] = data.pop("_ingested", T0 + timedelta(days=1))
        unknown = set(data) - set(columns)
        assert not unknown, f"columnas que Bronze no tiene: {unknown}"
        rows.append(tuple(data.get(column) for column in columns))
    return values_df(spark, rows, ddl)


def _split_ddl(ddl: str) -> list[str]:
    parts, depth, current = [], 0, ""
    for char in ddl:
        depth += char == "<"
        depth -= char == ">"
        if char == "," and depth == 0:
            parts.append(current.strip())
            current = ""
        else:
            current += char
    parts.append(current.strip())
    return parts


def _literal(value: object, sql_type: str) -> str:
    if value is None:
        return f"CAST(NULL AS {sql_type})"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return f"TIMESTAMP '{value.astimezone(UTC):%Y-%m-%d %H:%M:%S}+00:00'"
    if isinstance(value, str):
        escaped = value.replace("\\", "\\\\").replace("'", "\\'")
        return f"'{escaped}'"
    return f"CAST({value} AS {sql_type})"


def values_df(spark: SparkSession, rows: list[tuple], ddl: str) -> DataFrame:
    """DataFrame desde una lista de tuplas con `VALUES` de SQL.

    `createDataFrame` lanza un worker de Python en cada acción, y en Windows eso tarda segundos
    por test; con `VALUES` todo el trabajo queda en la JVM.
    """
    columns = [part.split(" ", 1) for part in _split_ddl(ddl)]
    names = ", ".join(name for name, _ in columns)
    if not rows:
        raise ValueError("values_df necesita al menos una fila")
    body = ", ".join(
        "(" + ", ".join(_literal(v, t) for v, (_, t) in zip(row, columns, strict=True)) + ")"
        for row in rows
    )
    return spark.sql(f"SELECT * FROM VALUES {body} AS t({names})")


def keys_df(spark: SparkSession, ddl: str, *rows: tuple) -> DataFrame:
    """Tabla Silver de referencia (sessions o drivers) con sólo las columnas de la clave."""
    return values_df(spark, list(rows), ddl)
