"""El perfilado corre sobre recortes reales, sin red (S1-CA-01 y S1-CA-07)."""

import json
from pathlib import Path

import pytest

from exploration import profiling as pf
from exploration.spec import DOCUMENTED_FIELDS, ENDPOINTS, NATURAL_KEYS

FIXTURES = Path(__file__).parent / "fixtures" / "openf1"


def load(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_fixture_recortada_con_clave_unica_y_campos_documentados(endpoint):
    records = load(endpoint)
    assert 0 < len(records) <= 50
    assert pf.count_duplicates(records, NATURAL_KEYS[endpoint]) == 0
    assert pf.count_null_keys(records, NATURAL_KEYS[endpoint]) == 0
    assert set(pf.field_profile(records)) <= DOCUMENTED_FIELDS[endpoint]


def test_vueltas_reales_sin_huecos_ni_huerfanas():
    laps = load("laps")
    assert pf.lap_gaps(laps) == {}
    assert pf.orphan_laps(laps, load("drivers")) == 0


def test_condiciones_reales_para_estratificar():
    flags = pf.race_flags(load("race_control"), load("weather"))
    assert flags["rain"] and flags["safety_car"] and flags["vsc"]
