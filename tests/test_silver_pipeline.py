"""El archivo del pipeline con un `dp` y un `spark` falsos: nombres, expectativas y dependencias.

El `pyspark.pipelines` de código abierto no trae `expect*` ni `private` (son del runtime de
Databricks), así que el archivo no se puede ejecutar aquí; esto comprueba que lo que declara es
coherente. Que el pipeline corra de verdad lo comprueba la primera corrida en Databricks.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from pitwall.bronze import ENDPOINTS

pyspark = pytest.importorskip("pyspark")

from pitwall import silver  # noqa: E402

pytestmark = pytest.mark.spark

PIPELINE = Path(__file__).parent.parent / "pipelines" / "silver.py"
CONFIG = {
    "pitwall.src_path": "src",
    "pitwall.bronze_schema": "pitwall.bronze",
    "pitwall.silver_schema": "pitwall.silver",
}


class FakeDp:
    def __init__(self):
        self.datasets: dict[str, dict] = {}

    def materialized_view(self, name, private=False, comment=None):
        def register(function):
            self.datasets[name] = {
                "private": private,
                "function": function,
                "rules": getattr(function, "rules", {}),
                "fail_rules": getattr(function, "fail_rules", {}),
            }
            return function

        return register

    def expect_all(self, rules):
        def decorate(function):
            function.rules = {**getattr(function, "rules", {}), **rules}
            return function

        return decorate

    def expect_or_fail(self, description, constraint):
        def decorate(function):
            function.fail_rules = {**getattr(function, "fail_rules", {}), description: constraint}
            return function

        return decorate

    def expect(self, description, constraint):
        return self.expect_all({description: constraint})


class FakeFrame:
    """Un DataFrame que sólo sabe unirse con otro: lo único que el pipeline le pide."""

    def unionByName(self, other):  # noqa: N802 (nombre de la API de Spark)
        return self


class FakeSpark:
    def __init__(self):
        self.reads: list[str] = []
        self.conf = SimpleNamespace(get=CONFIG.__getitem__)
        self.read = SimpleNamespace(table=self._table)

    def _table(self, name):
        self.reads.append(name)
        return FakeFrame()


@pytest.fixture
def pipeline(monkeypatch):
    dp, spark = FakeDp(), FakeSpark()
    monkeypatch.setattr(pyspark, "pipelines", dp, raising=False)
    functions = (
        "checked_frame",
        "silver_frame",
        "quarantine_frame",
        "pit_coverage_frame",
        "extraction_summary",
    )
    for function in functions:
        monkeypatch.setattr(silver, function, lambda *args, **kwargs: FakeFrame())
    exec(compile(PIPELINE.read_text(encoding="utf-8"), str(PIPELINE), "exec"), {"spark": spark})
    return dp, spark


def dependencies(pipeline_fixture):
    """Para cada dataset, qué tablas lee al evaluarse."""
    dp, spark = pipeline_fixture
    graph = {}
    for name, dataset in dp.datasets.items():
        spark.reads.clear()
        dataset["function"]()
        graph[name] = list(spark.reads)
    return graph


def test_define_tres_datasets_por_tabla_y_la_cobertura_de_pit(pipeline):
    dp, _ = pipeline
    expected = {"dq_pit_coverage", "dq_extractions"}
    for spec in silver.SPECS:
        expected |= {f"checked_{spec.name}", spec.name, f"{spec.name}_quarantine"}
    assert set(dp.datasets) == expected


def test_solo_las_etapas_de_validacion_son_privadas(pipeline):
    dp, _ = pipeline
    private = {name for name, d in dp.datasets.items() if d["private"]}
    assert private == {f"checked_{spec.name}" for spec in silver.SPECS}


def test_toda_lectura_apunta_a_bronze_o_a_un_dataset_definido(pipeline):
    dp, _ = pipeline
    public = {name for name, d in dp.datasets.items() if not d["private"]}
    for name, reads in dependencies(pipeline).items():
        for table in reads:
            if table.startswith("pitwall.bronze."):
                assert table.removeprefix("pitwall.bronze.") in ENDPOINTS, (name, table)
            elif table.startswith("pitwall.silver."):
                assert table.removeprefix("pitwall.silver.") in public, (name, table)
            else:
                assert table in dp.datasets and dp.datasets[table]["private"], (name, table)


def test_el_grafo_no_tiene_ciclos_y_laps_espera_a_sessions_y_drivers(pipeline):
    graph = {
        name: [t.removeprefix("pitwall.silver.") for t in reads if "bronze" not in t]
        for name, reads in dependencies(pipeline).items()
    }
    resolved: set[str] = set()
    while len(resolved) < len(graph):
        ready = {n for n, deps in graph.items() if n not in resolved and set(deps) <= resolved}
        assert ready, f"ciclo o dependencia sin definir: {set(graph) - resolved}"
        resolved |= ready
    # DQ-06 espera a la extracción de sessions y drivers (checked_*), no a sus tablas limpias.
    assert {"checked_sessions", "checked_drivers"} <= set(graph["checked_laps"])


def test_las_expectativas_estan_donde_dice_la_spec(pipeline):
    dp, _ = pipeline
    rules = {name: set(d["rules"]) for name, d in dp.datasets.items()}
    assert "DQ-03_lap_duration_plausible" in rules["laps"]
    assert {"DQ-04_compound_conocido", "DQ-05_stints_sin_solapamiento"} <= rules["stints"]
    assert "DQ-01_clave_no_nula" in rules["checked_laps"]
    assert "DQ-06_integridad_referencial" in rules["checked_laps"]
    assert "DQ-06_integridad_referencial" not in rules["checked_weather"]
    assert rules["dq_pit_coverage"] == {"DQ-07_pit_cubre_las_salidas"}
    assert {"DQ-05_rango_de_vueltas_no_vacio"} <= rules["stints"]
    assert not rules["laps_quarantine"] and not rules["weather"]


def test_pit_stops_lee_la_tabla_pit_de_bronze(pipeline):
    reads = dependencies(pipeline)["checked_pit_stops"]
    assert reads == ["pitwall.bronze.pit"]


def test_cada_etapa_checked_falla_si_la_cuarentena_pasa_del_umbral(pipeline):
    dp, _ = pipeline
    name, constraint = silver.quarantine_tolerance_rule()
    for dataset, definition in dp.datasets.items():
        expected = {name: constraint} if dataset.startswith("checked_") else {}
        assert definition["fail_rules"] == expected, dataset
