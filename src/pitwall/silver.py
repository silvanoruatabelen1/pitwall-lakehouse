"""Silver: de Bronze a tablas tipadas, validadas y sin repetidos (SPEC-003 §3, §6 y §7).

Cada función recibe y devuelve DataFrames: no lee tablas ni escribe, así que se prueba con Spark
local y datos sintéticos. El pipeline (`pipelines/silver.py`) sólo las conecta.

Orden de las etapas, el que fija el diseño de S4:

1. **Última extracción** de cada (temporada, session_key de la ruta). Una extracción es un archivo
   (`part-<run_id>.json.gz`); lo que sólo estaba en una extracción vieja se descarta, porque la
   fuente ya no lo entrega.
2. **Validación**: reglas bloqueantes (DQ-01 clave nula, DQ-06 huérfana). Una fila que falla
   conserva todas sus reglas fallidas en `_failed_rules`.
3. **Deduplicación** de las filas válidas (DQ-02): gana el archivo más reciente. Si la clave se
   repite *dentro* del archivo ganador: las copias idénticas (p. ej. Bronze recargado) se
   colapsan en una y las demás quedan como `duplicate`, contadas; si el contenido difiere no hay
   forma objetiva de elegir y todas las copias van a cuarentena con DQ-02.

Toda fila de la última extracción termina con una `_disposition`: `valid` (Silver), `quarantine`,
`superseded` (la reemplazó otro archivo para la misma clave) o `duplicate` (copia idéntica
colapsada). Silver y cuarentena se arman con filtros de esa columna, de modo que ninguna fila
queda sin destino. Las filas de extracciones reemplazadas no llegan a tener destino: las cuenta
`extraction_summary`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import reduce

from pyspark.sql import Column, DataFrame, Window
from pyspark.sql import functions as F

# El directorio del archivo (`.../endpoint=X/season=Y/session_key=N`) identifica una extracción:
# no depende de que la ruta tenga una partición concreta.
EXTRACTION_DIR = r"/[^/]*$"
LINEAGE = ("_source_file", "_ingested_at", "_file_modified_at")
# Auto Loader deja aquí lo que no cuadra con el tipo de la columna. No va a Silver, pero se
# conserva en la cuarentena y se cuenta.
RESCUED = "_rescued_data"
TOLERANCE_COLUMNS = ("_total_rows", "_quarantined_rows")
COMPOUNDS = ("SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET")

# Tolerancia de cuarentena (SPEC-003 §6): si las reglas bloqueantes (DQ-01, DQ-02 y DQ-06) mandan a
# cuarentena más de esta fracción de las filas de la última extracción de una tabla, la
# actualización falla y esa tabla conserva su último estado bueno. Las advertencias no cuentan.
# Es el único lugar donde vive el umbral.
QUARANTINE_TOLERANCE = 0.01

VALID, QUARANTINE, SUPERSEDED, DUPLICATE = "valid", "quarantine", "superseded", "duplicate"


@dataclass(frozen=True)
class Reference:
    """DQ-06: cada fila debe tener su par en una tabla Silver de referencia."""

    table: str
    columns: tuple[str, ...]


@dataclass(frozen=True)
class TableSpec:
    name: str  # tabla Silver
    source: str  # tabla Bronze
    keys: tuple[str, ...]  # columnas Silver de la clave
    columns: tuple[str, ...]  # expresiones SQL sobre Bronze, con su alias
    references: tuple[Reference, ...] = ()
    # Advertencias (DQ-03, 04, 05): (nombre de la expectativa, restricción sobre columnas Silver).
    warnings: tuple[tuple[str, str], ...] = ()
    # Columna derivada que sólo tiene sentido entre filas ya válidas.
    derive: Callable[[DataFrame], DataFrame] | None = None


def _ts(name: str) -> str:
    """Fecha de texto a timestamp. Un texto que no parsea queda nulo: si es parte de la clave,
    la fila va a cuarentena por DQ-01; si no, queda sin fecha (el Paso 0 de S4 midió 0 casos)."""
    return f"try_cast({name} AS TIMESTAMP) AS {name}"


def flag_stint_overlaps(df: DataFrame) -> DataFrame:
    """Marca los stints cuyo rango de vueltas se pisa con el de uno anterior del mismo piloto.

    Un stint con `lap_end < lap_start` (p. ej. 1 a 0: el piloto paró antes de completar una
    vuelta) es un rango vacío, no un solapamiento: no se compara ni cuenta como anterior.
    """
    previous = (
        Window.partitionBy("session_key", "driver_number")
        .orderBy("stint_number")
        .rowsBetween(Window.unboundedPreceding, -1)
    )
    non_empty = F.col("lap_end") >= F.col("lap_start")
    latest_end = F.max(F.when(non_empty, F.col("lap_end"))).over(previous)
    overlaps = non_empty & (F.col("lap_start") <= latest_end)
    return df.withColumn("overlaps_previous_stint", F.coalesce(overlaps, F.lit(False)))


SPECS: tuple[TableSpec, ...] = (
    TableSpec(
        name="meetings",
        source="meetings",
        keys=("meeting_key",),
        columns=(
            "meeting_key",
            "year",
            "meeting_name",
            "meeting_official_name",
            "circuit_key",
            "circuit_short_name",
            "circuit_type",
            "country_key",
            "country_code",
            "country_name",
            "location",
            _ts("date_start"),
            _ts("date_end"),
            "gmt_offset",
            "is_cancelled",
            "season",
        ),
    ),
    TableSpec(
        name="sessions",
        source="sessions",
        keys=("session_key",),
        columns=(
            "session_key",
            "meeting_key",
            "year",
            "session_name",
            "session_type",
            "circuit_key",
            "circuit_short_name",
            "country_key",
            "country_code",
            "country_name",
            "location",
            _ts("date_start"),
            _ts("date_end"),
            "gmt_offset",
            "is_cancelled",
            "season",
        ),
    ),
    TableSpec(
        name="drivers",
        source="drivers",
        keys=("session_key", "driver_number"),
        # Sin country_code: está obsoleto en la documentación de OpenF1 (contrato de datos §3).
        columns=(
            "session_key",
            "driver_number",
            "meeting_key",
            "name_acronym",
            "full_name",
            "first_name",
            "last_name",
            "broadcast_name",
            "team_name",
            "team_colour",
            "headshot_url",
            "season",
        ),
    ),
    TableSpec(
        name="laps",
        source="laps",
        keys=("session_key", "driver_number", "lap_number"),
        columns=(
            "session_key",
            "driver_number",
            "lap_number",
            "meeting_key",
            _ts("date_start"),
            "lap_duration",
            "duration_sector_1",
            "duration_sector_2",
            "duration_sector_3",
            "is_pit_out_lap",
            "i1_speed",
            "i2_speed",
            "st_speed",
            "segments_sector_1",
            "segments_sector_2",
            "segments_sector_3",
            "season",
        ),
        references=(
            Reference("sessions", ("session_key",)),
            Reference("drivers", ("session_key", "driver_number")),
        ),
        warnings=(
            ("DQ-03_lap_duration_plausible", "coalesce(lap_duration BETWEEN 60 AND 200, false)"),
        ),
    ),
    TableSpec(
        name="stints",
        source="stints",
        keys=("session_key", "driver_number", "stint_number"),
        columns=(
            "session_key",
            "driver_number",
            "stint_number",
            "meeting_key",
            "compound",
            "lap_start",
            "lap_end",
            "tyre_age_at_start",
            "season",
        ),
        warnings=(
            # Un compuesto nulo no cumple: se escribe explícito en lugar de depender del NULL.
            (
                "DQ-04_compound_conocido",
                "coalesce(compound IN (" + ", ".join(f"'{c}'" for c in COMPOUNDS) + "), false)",
            ),
            ("DQ-05_stints_sin_solapamiento", "NOT overlaps_previous_stint"),
            ("DQ-05_limites_de_vueltas_no_nulos", "lap_start IS NOT NULL AND lap_end IS NOT NULL"),
            # Rangos vacíos (1 a 0) o invertidos (3 a 1): no solapan, pero no se esconden.
            ("DQ-05_rango_de_vueltas_no_vacio", "coalesce(lap_end >= lap_start, false)"),
        ),
        derive=flag_stint_overlaps,
    ),
    TableSpec(
        name="pit_stops",
        source="pit",
        keys=("session_key", "driver_number", "lap_number"),
        # `pit_duration` es obsoleto y igual a `lane_duration` (H6 del contrato): no se guarda.
        columns=(
            "session_key",
            "driver_number",
            "lap_number",
            "meeting_key",
            _ts("date"),
            "lane_duration",
            "stop_duration",
            "season",
        ),
    ),
    TableSpec(
        name="race_control",
        source="race_control",
        keys=("session_key", "date", "message_hash"),
        # Dos mensajes distintos pueden compartir el instante: el mensaje entra en la clave por su
        # hash. Un mensaje nulo da hash nulo y la fila cae en DQ-01.
        columns=(
            "session_key",
            _ts("date"),
            "sha2(message, 256) AS message_hash",
            "message",
            "category",
            "flag",
            "scope",
            "lap_number",
            "driver_number",
            "sector",
            "meeting_key",
            "season",
        ),
    ),
    TableSpec(
        name="weather",
        source="weather",
        keys=("session_key", "date"),
        columns=(
            "session_key",
            _ts("date"),
            "air_temperature",
            "track_temperature",
            "humidity",
            "pressure",
            "wind_direction",
            "wind_speed",
            # La fuente entrega 0 o 1; otro valor queda nulo en lugar de pasar por verdadero.
            "CASE WHEN rainfall = 1 THEN true WHEN rainfall = 0 THEN false END AS rainfall",
            "meeting_key",
            "season",
        ),
    ),
)
BY_NAME = {spec.name: spec for spec in SPECS}


def _mark_latest(bronze: DataFrame) -> DataFrame:
    """Agrega `_is_latest`: la fila pertenece al archivo más reciente de su extracción.

    Una extracción es el directorio del archivo (temporada y session_key en la ruta); se ordena
    por `_file_modified_at` y, ante empate, por `_source_file`, que sólo desempata de forma
    determinista. `_ingested_at` no sirve: es la hora de carga y puede empatar al recargar. Se
    usa la ruta y no el contenido: una fila con la clave nula en el contenido igual pertenece a
    su extracción.
    """
    stamp = F.struct("_file_modified_at", "_source_file")
    extraction = Window.partitionBy(F.regexp_replace("_source_file", EXTRACTION_DIR, ""))
    return bronze.withColumn("_is_latest", stamp.eqNullSafe(F.max(stamp).over(extraction)))


def latest_extraction(bronze: DataFrame) -> DataFrame:
    """Sólo las filas del archivo más reciente de cada extracción."""
    return _mark_latest(bronze).where("_is_latest").drop("_is_latest")


def extraction_summary(table: str, bronze: DataFrame) -> DataFrame:
    """Una fila: cuántas filas de Bronze quedan fuera por pertenecer a una extracción vieja."""
    marked = _mark_latest(bronze)
    return marked.agg(
        F.lit(table).alias("silver_table"),
        F.count(F.lit(1)).alias("bronze_rows"),
        F.coalesce(F.sum(F.when(F.col("_is_latest"), 1).otherwise(0)), F.lit(0)).alias(
            "latest_rows"
        ),
        F.countDistinct("_source_file").alias("files"),
        F.countDistinct(F.when(F.col("_is_latest"), F.col("_source_file"))).alias("latest_files"),
    ).withColumn("replaced_rows", F.col("bronze_rows") - F.col("latest_rows"))


def _orphans(
    df: DataFrame, spec: TableSpec, refs: Mapping[str, DataFrame], keyed: Column
) -> tuple[DataFrame, Column]:
    """Une con cada tabla de referencia y devuelve (df con marcas, condición de huérfana).

    La referencia dice sólo que la clave *existe* en la extracción de la tabla de referencia, no
    que su fila haya salido limpia: un piloto repetido con datos conflictivos sigue siendo un
    piloto de esa sesión, y sus vueltas no son huérfanas por eso.
    """
    orphan = F.lit(False)
    for ref in spec.references:
        marker = f"_found_in_{ref.table}"
        side = refs[ref.table].select(*ref.columns).distinct()
        side = side.select(
            *[F.col(c).alias(f"_ref_{ref.table}_{c}") for c in ref.columns],
            F.lit(True).alias(marker),
        )
        on = reduce(
            lambda a, b: a & b,
            [F.col(c) == F.col(f"_ref_{ref.table}_{c}") for c in ref.columns],
        )
        df = df.join(side, on, "left")
        # Sólo se juzga la integridad de las filas con clave completa: las demás ya fallan DQ-01.
        orphan = orphan | (keyed & F.col(marker).isNull())
    return df, orphan


def _business_columns(spec: TableSpec) -> list[str]:
    return [column.rsplit(" AS ", 1)[-1] for column in spec.columns]


def checked_frame(
    bronze: DataFrame, spec: TableSpec, refs: Mapping[str, DataFrame] | None = None
) -> DataFrame:
    """Todas las filas de la última extracción, tipadas, con `_failed_rules` y `_disposition`.

    Los predicados no pueden dar nulo: `isNull`, el marcador de una unión por la izquierda y
    `size` de un arreglo sin nulos son siempre verdadero o falso. Por eso cada fila queda en
    exactamente una de las ramas `valid`, `quarantine`, `superseded` o `duplicate`.

    Las reglas bloqueantes (DQ-01, DQ-06) sólo dependen de la clave, así que dos copias de una
    misma clave tienen la misma validez y validar antes de deduplicar no deja ganar a una copia
    vieja sobre una nueva inválida. Si una regla bloqueante pasara a depender del contenido, ese
    orden tendría que revisarse.
    """
    typed = latest_extraction(bronze).selectExpr(*spec.columns, RESCUED, *LINEAGE)
    null_key = reduce(lambda a, b: a | b, [F.col(k).isNull() for k in spec.keys])
    typed, orphan = _orphans(typed, spec, refs or {}, ~null_key)
    marked = typed.select(
        *[c for c in typed.columns if not c.startswith(("_ref_", "_found_in_"))],
        F.array_compact(
            F.array(F.when(null_key, F.lit("DQ-01")), F.when(orphan, F.lit("DQ-06")))
        ).alias("_failed_rules"),
    )

    failed = marked.where(F.size("_failed_rules") > 0).withColumn("_disposition", F.lit(QUARANTINE))
    passing = marked.where(F.size("_failed_rules") == 0)

    # Entre las copias de una clave: las de archivos viejos quedan reemplazadas; entre las del
    # archivo más nuevo, las idénticas se colapsan en una y las que difieren van a cuarentena.
    by_key = Window.partitionBy(*spec.keys)
    stamp = F.struct("_file_modified_at", "_source_file")
    content = F.xxhash64(*[F.col(c) for c in _business_columns(spec)])
    passing = (
        passing.withColumn("_is_newest", stamp.eqNullSafe(F.max(stamp).over(by_key)))
        .withColumn("_content", content)
        .withColumn("_copies", F.sum(F.when(F.col("_is_newest"), 1).otherwise(0)).over(by_key))
        .withColumn(
            "_variants",
            F.size(F.collect_set(F.when(F.col("_is_newest"), F.col("_content"))).over(by_key)),
        )
        .withColumn(
            "_ordinal",
            F.row_number().over(
                Window.partitionBy(*spec.keys, "_is_newest").orderBy("_ingested_at", "_source_file")
            ),
        )
    )
    conflict = F.col("_is_newest") & (F.col("_copies") > 1) & (F.col("_variants") > 1)
    exact_copy = F.col("_is_newest") & (F.col("_copies") > 1) & (F.col("_ordinal") > 1)
    passing = (
        passing.withColumn(
            "_failed_rules",
            F.when(conflict, F.array(F.lit("DQ-02"))).otherwise(F.col("_failed_rules")),
        )
        .withColumn(
            "_disposition",
            F.when(~F.col("_is_newest"), F.lit(SUPERSEDED))
            .when(conflict, F.lit(QUARANTINE))
            .when(exact_copy, F.lit(DUPLICATE))
            .otherwise(F.lit(VALID)),
        )
        .drop("_is_newest", "_content", "_copies", "_variants", "_ordinal")
    )
    # Totales de toda la tabla, para la tolerancia: una expectativa por fila no ve porcentajes.
    whole = Window.partitionBy(F.lit(1))
    return (
        failed.unionByName(passing)
        .withColumn("_total_rows", F.count(F.lit(1)).over(whole))
        .withColumn(
            "_quarantined_rows",
            F.sum(F.when(F.col("_disposition") == QUARANTINE, 1).otherwise(0)).over(whole),
        )
    )


def silver_frame(checked: DataFrame, spec: TableSpec) -> DataFrame:
    valid = checked.where(F.col("_disposition") == VALID).drop(
        "_failed_rules", "_disposition", RESCUED, *TOLERANCE_COLUMNS
    )
    if spec.derive:
        valid = spec.derive(valid)
    return valid.withColumn("_processed_at", F.current_timestamp())


def quarantine_frame(checked: DataFrame) -> DataFrame:
    rejected = checked.where(F.col("_disposition") == QUARANTINE).drop(
        "_disposition", *TOLERANCE_COLUMNS
    )
    return rejected.withColumn("_processed_at", F.current_timestamp())


def quarantine_tolerance_rule() -> tuple[str, str]:
    """Restricción de `expect_or_fail`: se cumple si la cuarentena no pasa del umbral."""
    return (
        "DQ_tolerancia_de_cuarentena",
        f"_quarantined_rows <= {QUARANTINE_TOLERANCE} * _total_rows",
    )


def blocking_expectations(spec: TableSpec) -> dict[str, str]:
    """Expectativas de advertencia sobre `checked`: dan las métricas de las reglas bloqueantes.

    No descartan nada (el destino de cada fila lo decide `_disposition`); cuentan, por regla,
    cuántas filas pasaron y cuántas fallaron, y eso queda en el registro de eventos.
    """
    rules = {
        "DQ-01_clave_no_nula": "NOT array_contains(_failed_rules, 'DQ-01')",
        "DQ-02_sin_clave_conflictiva_en_archivo": "NOT array_contains(_failed_rules, 'DQ-02')",
        "DQ-02_sin_duplicado_exacto": f"_disposition <> '{DUPLICATE}'",
        "DQ-02_no_reemplazada_por_otro_archivo": f"_disposition <> '{SUPERSEDED}'",
        # No es una regla de la SPEC: cuenta los valores que Auto Loader no pudo tipar.
        "sin_datos_rescatados": f"{RESCUED} IS NULL",
    }
    if spec.references:
        rules["DQ-06_integridad_referencial"] = "NOT array_contains(_failed_rules, 'DQ-06')"
    return rules


def pit_coverage_frame(laps: DataFrame, pit_stops: DataFrame, sessions: DataFrame) -> DataFrame:
    """DQ-07: por sesión, vueltas de salida de boxes y filas de `pit` (reporte de cobertura)."""
    exits = laps.groupBy("session_key").agg(
        F.count_if(F.col("is_pit_out_lap")).alias("pit_out_laps")
    )
    stops = pit_stops.groupBy("session_key").agg(F.count(F.lit(1)).alias("pit_rows"))
    return (
        exits.join(stops, "session_key", "left")
        .join(sessions.select("session_key", "year", "circuit_short_name"), "session_key", "left")
        .withColumn("pit_rows", F.coalesce(F.col("pit_rows"), F.lit(0)))
    )


PIT_COVERAGE_RULE = ("DQ-07_pit_cubre_las_salidas", "pit_out_laps = 0 OR pit_rows > 0")
