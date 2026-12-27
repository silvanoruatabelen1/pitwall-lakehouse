# Databricks notebook source
# MAGIC %md
# MAGIC # Reporte de calidad de la corrida
# MAGIC Una fila por control en `pitwall.quality.run_report`: Bronze contra el manifiesto, Bronze =
# MAGIC Silver + cuarentena + descartes, claves de Silver y Gold, expectativas, re-extracciones
# MAGIC vacías y filas de Gold. La lógica y la severidad de cada control están en
# MAGIC `src/pitwall/quality.py`. El reporte se escribe **antes** de fallar: si hay un error la
# MAGIC tarea falla (y el job avisa por correo) pero el detalle queda guardado.

# COMMAND ----------

import json
import sys
from datetime import datetime, timezone

sys.path.append(dbutils.widgets.get("src_path"))

from pitwall import quality
from pitwall.gold import TABLES
from pitwall.silver import PIT_COVERAGE_RULE, SPECS

layout = quality.Layout(report=dbutils.widgets.get("report_table"))
run_id = dbutils.widgets.get("run_id")


def run_sql(sql):
    return [row.asDict() for row in spark.sql(sql).collect()]


# COMMAND ----------

with open(dbutils.widgets.get("manifest_path"), encoding="utf-8") as manifest_file:
    manifest = manifest_file.read()

spark.sql(quality.REPORT_DDL.format(table=layout.report))
previous = {
    row["scope"]: int(row["observed"])
    for row in run_sql(quality.previous_gold_sql(layout.report, run_id))
}
# Advertencias de Silver (DQ-03, 04, 05) y DQ-07 sobre `dq_pit_coverage`, medidas sobre las tablas
# publicadas: Silver se recalcula entera en cada actualización, así que es lo mismo que contó la
# actualización y no depende del registro de eventos ni del identificador del pipeline.
rules = [
    (f"{layout.silver}.{spec.name}", name, constraint)
    for spec in SPECS
    for name, constraint in spec.warnings
]
rules.append((f"{layout.silver}.dq_pit_coverage", *PIT_COVERAGE_RULE))

controls = quality.collect(
    run_sql, manifest, SPECS, TABLES, layout, previous_gold=previous, expectation_rules=rules
)

# COMMAND ----------

# `timezone.utc` y no `datetime.UTC` (3.11+): el bundle no fija la versión del entorno serverless
# y un ImportError acá costaría una corrida completa del job.
run_ts = datetime.now(timezone.utc)  # noqa: UP017
# Un repair run del job repite el `run_id`: se reemplazan las filas de esa corrida, no se duplican.
spark.sql(quality.delete_run_sql(layout.report, run_id))
spark.sql(quality.insert_sql(layout.report, run_id, run_ts, controls))
print(quality.summary(controls))

errors = quality.failures(controls)
if errors:
    raise RuntimeError(
        f"{len(errors)} controles de calidad en error (detalle en {layout.report}, run_id "
        f"{run_id}): " + "; ".join(f"{c.layer}/{c.scope} {c.control}" for c in errors[:10])
    )

# COMMAND ----------

dbutils.notebook.exit(
    json.dumps(
        {"controls": len(controls), "warnings": len(quality.warnings(controls)), "errors": 0}
    )
)
