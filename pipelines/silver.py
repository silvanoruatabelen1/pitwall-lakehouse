"""Silver: pipeline de Lakeflow que sólo conecta la lógica de `src/pitwall/silver.py`.

Por cada tabla define tres vistas materializadas:

* `checked_<tabla>` (privada, no se publica): última extracción tipada, con `_failed_rules` y
  `_disposition`. Sus expectativas de advertencia dan las métricas de las reglas bloqueantes.
* `<tabla>`: las filas válidas, con las expectativas de advertencia (DQ-03, DQ-04, DQ-05).
* `<tabla>_quarantine`: las filas que violan una regla bloqueante, con `_failed_rules`.

Más `dq_pit_coverage` (DQ-07) y `dq_extractions` (filas de extracciones reemplazadas).
Parámetros desde `configuration` del pipeline (resources/silver.yml).
"""

import sys
from functools import reduce

from pyspark import pipelines as dp

sys.path.append(spark.conf.get("pitwall.src_path"))

from pitwall.silver import (
    PIT_COVERAGE_RULE,
    SPECS,
    blocking_expectations,
    checked_frame,
    extraction_summary,
    pit_coverage_frame,
    quarantine_frame,
    quarantine_tolerance_rule,
    silver_frame,
)

BRONZE = spark.conf.get("pitwall.bronze_schema")  # pitwall.bronze
SILVER = spark.conf.get("pitwall.silver_schema")  # pitwall.silver


def expectations(rules):
    """`expect_all` (advertencia: cuenta y conserva), o nada si la tabla no tiene reglas."""
    return dp.expect_all(rules) if rules else (lambda function: function)


def register(spec):
    checked = f"checked_{spec.name}"

    @dp.materialized_view(
        name=checked,
        private=True,
        comment=f"{spec.source}: última extracción con reglas bloqueantes y destino por fila",
    )
    @dp.expect_or_fail(*quarantine_tolerance_rule())  # si se pasa, la tabla no se refresca
    @expectations(blocking_expectations(spec))
    def checked_view():
        # DQ-06 mira si la clave existe en la extracción de la tabla de referencia (`checked_*`),
        # no si su fila salió limpia: así una fila en cuarentena no arrastra a sus dependientes.
        refs = {ref.table: spark.read.table(f"checked_{ref.table}") for ref in spec.references}
        return checked_frame(spark.read.table(f"{BRONZE}.{spec.source}"), spec, refs)

    @dp.materialized_view(
        name=spec.name,
        comment=f"Silver: {spec.source} tipada, validada y sin repetidos por clave {spec.keys}",
    )
    @expectations(dict(spec.warnings))
    def silver_view():
        return silver_frame(spark.read.table(checked), spec)

    @dp.materialized_view(
        name=f"{spec.name}_quarantine",
        comment=f"{spec.source}: filas que violan una regla bloqueante (_failed_rules)",
    )
    def quarantine_view():
        return quarantine_frame(spark.read.table(checked))


for spec in SPECS:
    register(spec)


@dp.materialized_view(
    name="dq_pit_coverage",
    comment="DQ-07: por sesión, vueltas de salida de boxes frente a filas de pit",
)
@dp.expect(*PIT_COVERAGE_RULE)
def pit_coverage():
    return pit_coverage_frame(
        spark.read.table(f"{SILVER}.laps"),
        spark.read.table(f"{SILVER}.pit_stops"),
        spark.read.table(f"{SILVER}.sessions"),
    )


@dp.materialized_view(
    name="dq_extractions",
    comment="Por tabla: filas de Bronze, filas de la última extracción y filas reemplazadas",
)
def extractions():
    frames = [
        extraction_summary(spec.name, spark.read.table(f"{BRONZE}.{spec.source}")) for spec in SPECS
    ]
    return reduce(lambda a, b: a.unionByName(b), frames)
