"""Bronze: una tabla Delta por endpoint, cargada con Auto Loader (SPEC-003 §2 y §7).

Sin dependencia de pyspark: la sesión de Spark llega como parámetro y el linaje se expresa en SQL,
así el armado del stream se prueba sin Spark ni Java.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

# Un directorio `endpoint=X` del volumen por tabla; un test lo compara con el extractor.
ENDPOINTS = (
    "drivers",
    "laps",
    "meetings",
    "pit",
    "race_control",
    "sessions",
    "stints",
    "weather",
)

LINEAGE = (
    "_metadata.file_path AS _source_file",
    "current_timestamp() AS _ingested_at",
    "_metadata.file_modification_time AS _file_modified_at",
)


def reader_options(schema_location: str) -> dict[str, str]:
    """Opciones de Auto Loader. El modo de evolución queda en su valor por defecto con
    ``schemaLocation`` y sin esquema, ``addNewColumns``: ante una columna nueva el stream falla,
    guarda el esquema ampliado y arranca bien en el intento siguiente."""
    return {
        "cloudFiles.format": "json",
        "cloudFiles.schemaLocation": schema_location,
        "cloudFiles.inferColumnTypes": "true",
        # Sólo `season` sale de la ruta. Medido en S3: si `session_key` también se declara, el
        # valor de la ruta pisa al del contenido sin aviso.
        "cloudFiles.partitionColumns": "season",
    }


def ingest_endpoint(
    spark: Any, endpoint: str, landing_path: str, state_path: str, target_schema: str
) -> dict[str, int]:
    """Carga los archivos nuevos de un endpoint y devuelve cuántas filas leyó."""
    state = f"{state_path}/{endpoint}"
    stream = (
        spark.readStream.format("cloudFiles")
        .options(**reader_options(f"{state}/schema"))
        .load(f"{landing_path}/endpoint={endpoint}")
        .selectExpr("*", *LINEAGE)
    )
    query = (
        stream.writeStream.option("checkpointLocation", f"{state}/checkpoint")
        .option("mergeSchema", "true")  # la tabla Delta acompaña al esquema que evoluciona
        .trigger(availableNow=True)
        .toTable(f"{target_schema}.{endpoint}")
    )
    query.awaitTermination()
    # El atributo, no la clave: `progress["numInputRows"]` puede ser None (pasó en serverless al
    # escribir con toTable), y el atributo suma entonces las filas de las fuentes.
    # Límite: Spark guarda en recentProgress los últimos 100 micro-lotes (por defecto); si una
    # corrida hiciera más, esta métrica contaría de menos. Los datos no se ven afectados.
    return {"input_rows": sum(progress.numInputRows for progress in query.recentProgress)}


class IngestError(RuntimeError):
    def __init__(self, failed: dict[str, str]) -> None:
        super().__init__("Bronze falló en " + "; ".join(f"{k}: {v}" for k, v in failed.items()))
        self.failed = failed


def ingest_all(
    endpoints: Iterable[str], ingest_one: Callable[[str], dict[str, int]]
) -> dict[str, dict[str, int]]:
    """Recorre todos los endpoints aunque alguno falle y falla al final.

    Así un solo reintento de la tarea resuelve todos los endpoints que hayan cambiado de esquema
    a la vez, en lugar de gastar un reintento por cada uno.
    """
    done: dict[str, dict[str, int]] = {}
    failed: dict[str, str] = {}
    for endpoint in endpoints:
        try:
            done[endpoint] = ingest_one(endpoint)
        except Exception as exc:
            failed[endpoint] = str(exc).split("\n")[0][:300]
            print(f"bronze {endpoint}: FALLÓ: {failed[endpoint]}")
        else:
            print(f"bronze {endpoint}: {done[endpoint]['input_rows']} filas nuevas")
    if failed:
        raise IngestError(failed)
    return done
