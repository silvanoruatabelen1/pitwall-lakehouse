"""`pitwall.gold`: orden, claves y adaptación del SQL, sin Spark."""

from __future__ import annotations

import re

import pytest

from pitwall.gold import (
    BY_NAME,
    GOLD_DIR,
    INJECTED_FAILURE_SQL,
    RACE_FILTER,
    TABLES,
    read_sql,
    run_all,
    statement,
    to_local,
)

GOLD_REF = re.compile(r"pitwall\.gold\.(\w+)")


def test_hay_un_archivo_por_tabla_y_ninguno_de_mas():
    assert sorted(t.file for t in TABLES) == sorted(p.name for p in GOLD_DIR.glob("*.sql"))
    assert len(BY_NAME) == len(TABLES)


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_cada_archivo_crea_su_tabla_y_sólo_esa(table):
    creates = re.findall(r"CREATE\s+OR\s+REPLACE\s+TABLE\s+pitwall\.gold\.(\w+)", read_sql(table))
    assert creates == [table.name]
    assert table.keys, "toda tabla de Gold tiene una clave natural"


def test_cada_tabla_sólo_lee_de_gold_lo_que_ya_se_creó():
    """El orden numérico es el de dependencia: nadie lee una tabla que se crea más adelante."""
    created: set[str] = set()
    for table in TABLES:
        read = set(GOLD_REF.findall(statement(table))) - {table.name}
        assert read <= created, f"{table.name} lee {read - created} antes de que exista"
        created.add(table.name)


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_los_umbrales_no_se_repiten_fuera_de_model_params(table):
    """El umbral de combustible y los de vueltas viven sólo en `model_params`."""
    if table.name == "model_params":
        return
    sql = statement(table)
    assert "fuel_effect_s_per_lap" not in sql.replace("name = 'fuel_effect_s_per_lap'", "")
    assert not re.search(r"BETWEEN\s+60(\.0)?\s+AND\s+200", sql)


def test_statement_saca_comentarios_y_el_punto_y_coma():
    sql = statement(BY_NAME["dim_circuit"])
    assert not sql.endswith(";")
    assert all(not line.lstrip().startswith("--") for line in sql.splitlines())
    assert sql.startswith("CREATE OR REPLACE TABLE pitwall.gold.dim_circuit AS")


def test_to_local_renombra_tablas_sin_tocar_la_logica():
    sql = (
        "CREATE OR REPLACE TABLE pitwall.gold.x AS "
        "SELECT * FROM pitwall.silver.laps JOIN pitwall.gold.y USING (k)"
    )
    assert to_local(sql) == (
        "CREATE OR REPLACE TEMPORARY VIEW gold_x AS SELECT * FROM silver_laps JOIN gold_y USING (k)"
    )


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_to_local_no_deja_nombres_de_unity_catalog(table):
    assert "pitwall." not in to_local(statement(table))


@pytest.mark.parametrize("table", TABLES, ids=lambda t: t.name)
def test_quien_lee_sessions_sólo_toma_carreras_terminadas(table):
    """El calendario del año siguiente ya está publicado: toda lectura de `silver.sessions` filtra
    por `date_end`, como filtra las canceladas."""
    sql = statement(table)
    if "pitwall.silver.sessions" not in sql:
        return
    # Los mismos fragmentos con los que el reporte de calidad arma las carreras que compara.
    for fragment in RACE_FILTER:
        assert fragment in sql, fragment


def test_run_all_ejecuta_cada_tabla_en_orden_y_mide_el_tiempo():
    executed: list[str] = []
    ticks = iter(range(0, 1000, 3))
    results = run_all(executed.append, clock=lambda: next(ticks))
    assert executed == [statement(t) for t in TABLES]
    assert [r["table"] for r in results] == [t.name for t in TABLES]
    assert all(r["seconds"] == 3 for r in results)


def test_run_all_corta_en_la_primera_sentencia_que_falla():
    executed: list[str] = []

    def sql(text: str) -> None:
        executed.append(text)
        if "pitwall.gold.fct_clean_laps AS" in text:
            raise RuntimeError("falla de prueba")

    with pytest.raises(RuntimeError, match="falla de prueba"):
        run_all(sql)
    names = [t.name for t in TABLES]
    assert len(executed) == names.index("fct_clean_laps") + 1, "las siguientes no se ejecutan"


def test_falla_inducida_ocurre_antes_de_tocar_ninguna_tabla():
    executed: list[str] = []

    def sql(text: str) -> None:
        executed.append(text)
        if text == INJECTED_FAILURE_SQL:
            raise RuntimeError("TABLE_OR_VIEW_NOT_FOUND")

    with pytest.raises(RuntimeError, match="TABLE_OR_VIEW_NOT_FOUND"):
        run_all(sql, inject_failure="gold")
    assert executed == [INJECTED_FAILURE_SQL], "ninguna sentencia CREATE OR REPLACE llegó a correr"
    assert not re.search(r"CREATE\s+OR\s+REPLACE", INJECTED_FAILURE_SQL, re.IGNORECASE)


@pytest.mark.parametrize("value", ["silver", "GOLD", "golt", " gold"])
def test_run_all_rechaza_un_valor_de_falla_desconocido(value):
    executed: list[str] = []
    with pytest.raises(ValueError, match="inject_failure"):
        run_all(executed.append, inject_failure=value)
    assert executed == []
