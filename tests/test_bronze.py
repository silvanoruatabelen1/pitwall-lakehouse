"""Armado del stream de Bronze con un Spark falso: sin Spark, red ni Databricks."""

import pytest

from ingestion.openf1_urls import SESSION_ENDPOINTS
from ingestion.plan import CATALOGS
from pitwall.bronze import ENDPOINTS, IngestError, ingest_all, ingest_endpoint


class FakeStream:
    """Anota cada llamada de la cadena readStream → writeStream."""

    def __init__(self, progress):
        self.calls: dict = {"options": {}, "write_options": {}}
        self.recentProgress = progress

    def format(self, name):
        self.calls["format"] = name
        return self

    def options(self, **options):
        self.calls["options"] = options
        return self

    def load(self, path):
        self.calls["load"] = path
        return self

    def selectExpr(self, *columns):
        self.calls["columns"] = columns
        return self

    def option(self, name, value):
        self.calls["write_options"][name] = value
        return self

    def trigger(self, **trigger):
        self.calls["trigger"] = trigger
        return self

    def toTable(self, table):
        self.calls["table"] = table
        return self

    def awaitTermination(self):
        self.calls["awaited"] = True

    @property
    def readStream(self):
        return self

    @property
    def writeStream(self):
        return self


def run_endpoint(progress=()):
    spark = FakeStream(list(progress))
    metrics = ingest_endpoint(spark, "laps", "/Volumes/c/s/landing", "/Volumes/c/s/state", "c.b")
    return spark.calls, metrics


def test_reads_only_that_endpoint_and_writes_its_table():
    calls, _ = run_endpoint()
    assert calls["format"] == "cloudFiles"
    assert calls["load"] == "/Volumes/c/s/landing/endpoint=laps"
    assert calls["table"] == "c.b.laps"
    assert calls["trigger"] == {"availableNow": True}
    assert calls["awaited"]


def test_schema_and_checkpoint_are_per_endpoint():
    calls, _ = run_endpoint()
    assert calls["options"]["cloudFiles.schemaLocation"] == "/Volumes/c/s/state/laps/schema"
    assert calls["write_options"]["checkpointLocation"] == "/Volumes/c/s/state/laps/checkpoint"
    assert calls["write_options"]["mergeSchema"] == "true"


def test_only_season_comes_from_the_path():
    calls, _ = run_endpoint()
    assert calls["options"]["cloudFiles.partitionColumns"] == "season"
    assert calls["options"]["cloudFiles.inferColumnTypes"] == "true"
    # El modo de evolución queda en su valor por defecto.
    assert "cloudFiles.schemaEvolutionMode" not in calls["options"]


def test_adds_the_three_lineage_columns():
    calls, _ = run_endpoint()
    assert calls["columns"][0] == "*"
    aliases = [column.rsplit(" AS ", 1)[1] for column in calls["columns"][1:]]
    assert aliases == ["_source_file", "_ingested_at", "_file_modified_at"]


class FakeProgress(dict):
    """Como ``StreamingQueryProgress`` de PySpark cuando el JSON no trae el total: la clave vale
    ``None`` y sólo el atributo suma las filas de las fuentes."""

    def __init__(self, *source_rows):
        super().__init__(numInputRows=None)
        self.numInputRows = sum(source_rows)


def test_input_rows_add_up_all_micro_batches():
    _, metrics = run_endpoint([FakeProgress(3), FakeProgress(4)])
    assert metrics == {"input_rows": 7}
    assert run_endpoint()[1] == {"input_rows": 0}


def test_a_failed_endpoint_does_not_stop_the_others_but_fails_the_task():
    seen = []

    def ingest_one(endpoint):
        seen.append(endpoint)
        if endpoint in ("laps", "pit"):
            raise ValueError(f"UNKNOWN_FIELD en {endpoint}\ndetalle largo")
        return {"input_rows": 1}

    with pytest.raises(IngestError) as error:
        ingest_all(ENDPOINTS, ingest_one)
    assert seen == list(ENDPOINTS)
    assert error.value.failed == {
        "laps": "UNKNOWN_FIELD en laps",
        "pit": "UNKNOWN_FIELD en pit",
    }


def test_returns_metrics_when_everything_succeeds():
    assert ingest_all(("laps",), lambda _: {"input_rows": 2}) == {"laps": {"input_rows": 2}}


def test_every_extracted_endpoint_has_a_bronze_table():
    assert sorted(ENDPOINTS) == sorted({*SESSION_ENDPOINTS, *CATALOGS})
