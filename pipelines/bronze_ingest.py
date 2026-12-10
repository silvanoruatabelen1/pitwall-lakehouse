# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze: Auto Loader sobre el volumen de landing
# MAGIC Una tabla Delta por endpoint con los registros tal como llegan, más `season` (de la ruta) y
# MAGIC el linaje. Lee sólo los archivos que el checkpoint no vio. La lógica está en
# MAGIC `src/pitwall/bronze.py`; este notebook sólo recibe los parámetros del job.

# COMMAND ----------

import json
import sys

sys.path.append(dbutils.widgets.get("src_path"))

from pitwall.bronze import ENDPOINTS, ingest_all, ingest_endpoint

# COMMAND ----------

landing_path = dbutils.widgets.get("landing_path")
state_path = dbutils.widgets.get("state_path")
target_schema = dbutils.widgets.get("target_schema")

metrics = ingest_all(
    ENDPOINTS,
    lambda endpoint: ingest_endpoint(spark, endpoint, landing_path, state_path, target_schema),
)

# COMMAND ----------

dbutils.notebook.exit(json.dumps(metrics))
