# Databricks notebook source
# Prueba descartable del Paso 0 de S3: tres comportamientos de Auto Loader medidos en serverless.
# La lanza exploration/s3_probe.py. Sólo lee de raw.landing; escribe en un volumen temporal.

import gzip
import json
import os

from pyspark.sql import functions as F

probe = dbutils.widgets.get("probe_root")  # noqa: F821
LANDING = "/Volumes/pitwall/raw/landing/openf1"
results: dict = {"spark_version": spark.version}  # noqa: F821


def load(name: str, source: str, partitions: str) -> dict:
    """Una pasada availableNow de Auto Loader hacia Parquet, con las opciones dadas."""
    stream = (
        spark.readStream.format("cloudFiles")  # noqa: F821
        .option("cloudFiles.format", "json")
        .option("cloudFiles.schemaLocation", f"{probe}/state/{name}/schema")
        .option("cloudFiles.inferColumnTypes", "true")
        .option("cloudFiles.partitionColumns", partitions)
        .load(source)
        .select(
            "*",
            F.col("_metadata.file_path").alias("_source_file"),
            F.col("_metadata.file_modification_time").alias("_file_modified_at"),
        )
    )
    query = (
        stream.writeStream.format("parquet")
        .option("checkpointLocation", f"{probe}/state/{name}/checkpoint")
        .option("path", f"{probe}/out/{name}")
        .trigger(availableNow=True)
        .start()
    )
    try:
        query.awaitTermination()
    except Exception as exc:
        message = str(exc)
        return {
            "ok": False,
            "unknown_field": "UNKNOWN_FIELD" in message or "UnknownFieldException" in message,
            "error": message.split("\n")[0][:300],
        }
    return {"ok": True, "input_rows": sum(p["numInputRows"] for p in query.recentProgress)}


def describe(name: str) -> dict:
    df = spark.read.parquet(f"{probe}/out/{name}")  # noqa: F821
    return {
        "rows": df.count(),
        "schema": dict(df.dtypes),
        "rescued": df.where("_rescued_data IS NOT NULL").count(),
        "lineage_nulls": df.where("_source_file IS NULL OR _file_modified_at IS NULL").count(),
    }


def write_synthetic(relative: str, record: dict) -> None:
    path = f"{probe}/{relative}"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(gzip.compress((json.dumps(record) + "\n").encode()))


# 1. Archivos reales, tal como los leería Bronze (partición sólo `season`).
for endpoint in ("laps", "race_control"):
    run = load(endpoint, f"{LANDING}/endpoint={endpoint}", "season")
    out = describe(endpoint)
    df = spark.read.parquet(f"{probe}/out/{endpoint}")  # noqa: F821
    out["session_key_mismatch"] = df.where(
        F.regexp_extract("_source_file", r"session_key=(\d+)", 1).cast("long")
        != F.col("session_key")
    ).count()
    rerun = load(endpoint, f"{LANDING}/endpoint={endpoint}", "season")
    results[f"real_{endpoint}"] = {"run": run, **out, "rerun": rerun, "after": describe(endpoint)}

# 2. Columna en la ruta y también en el contenido, con valores distintos a propósito.
write_synthetic("synth/overlap/season=2024/session_key=111/a.json.gz", {"session_key": 222, "v": 1})
for name, partitions in (("both", "season,session_key"), ("season_only", "season")):
    run = load(f"overlap_{name}", f"{probe}/synth/overlap", partitions)
    entry: dict = {"run": run}
    if run["ok"]:
        entry.update(describe(f"overlap_{name}"))
        row = spark.read.parquet(f"{probe}/out/overlap_{name}").first()  # noqa: F821
        entry["session_key_value"] = str(row["session_key"])
        entry["rescued_value"] = row["_rescued_data"]
    results[f"overlap_{name}"] = entry

# 3. Modo de evolución por defecto: columna nueva y, aparte, un tipo que no coincide.
evolution = f"{probe}/synth/evolution"
write_synthetic("synth/evolution/season=2024/a.json.gz", {"v": 1})
steps = {"first": load("evolution", evolution, "season")}
write_synthetic("synth/evolution/season=2024/b.json.gz", {"v": 2, "nueva": "x"})
steps["new_column"] = load("evolution", evolution, "season")
steps["restart"] = load("evolution", evolution, "season")
write_synthetic("synth/evolution/season=2024/c.json.gz", {"v": 1.5, "nueva": "y"})
steps["type_mismatch"] = load("evolution", evolution, "season")
out = spark.read.option("mergeSchema", "true").parquet(f"{probe}/out/evolution")  # noqa: F821
steps["rows"] = sorted(
    (
        {k: row[k] for k in ("v", "nueva", "_rescued_data") if k in out.columns}
        for row in out.collect()  # tres filas sintéticas
    ),
    key=lambda r: str(r),
)
results["evolution"] = steps

# En un archivo y no en notebook.exit: un stream fallido, aunque su excepción se capture, hace
# fallar el comando del notebook y la salida se pierde.
with open(f"{probe}/results.json", "w", encoding="utf-8") as handle:
    json.dump(results, handle, default=str)
