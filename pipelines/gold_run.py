# Databricks notebook source
# MAGIC %md
# MAGIC # Gold: recálculo completo, una sentencia por tabla
# MAGIC Ejecuta los archivos de `sql/gold/` en el orden de `pitwall.gold.TABLES`. La lógica (orden,
# MAGIC texto de cada sentencia, falla inducida) está en `src/pitwall/gold.py` y se prueba allí;
# MAGIC este notebook sólo recibe los parámetros del job y pasa `spark.sql`. Sin reintentos: un
# MAGIC error de SQL es un error lógico (SPEC-002 §5).

# COMMAND ----------

import json
import sys

sys.path.append(dbutils.widgets.get("src_path"))

from pitwall.gold import run_all

# COMMAND ----------

results = run_all(spark.sql, inject_failure=dbutils.widgets.get("inject_failure"))
for result in results:
    print(f"{result['table']}: {result['seconds']} s")

# COMMAND ----------

dbutils.notebook.exit(json.dumps(results))
