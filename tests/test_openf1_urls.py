"""Test de contrato del 404 de OpenF1 (SPEC-001 v0.2, CA-07 y §5), sin red.

La premisa que mide S1: un 404 por "sin resultados" y un 404 por filtro inválido son la
misma respuesta. Por eso se distinguen antes de enviar, con plantillas de URL validadas.
"""

import json
from pathlib import Path

import pytest

from ingestion.openf1_urls import (
    BASE_URL,
    SESSION_ENDPOINTS,
    InvalidQueryError,
    Outcome,
    build_url,
    classify_response,
    validate_url,
)

FIXTURES = Path(__file__).parent / "fixtures" / "openf1"


def load(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


@pytest.fixture
def empty_pit() -> dict:
    """Consulta válida sin resultados: `pit` de una carrera sin filas (sesión 7787)."""
    return load("not_found_empty_pit")


@pytest.fixture
def invalid_filter() -> dict:
    """Filtro inválido: `meetings` no admite `session_key`."""
    return load("not_found_invalid_filter_meetings")


# --- CA-07: la respuesta no distingue, la plantilla sí ----------------------------------


def test_ca07_las_dos_respuestas_404_reales_son_indistinguibles(empty_pit, invalid_filter):
    """Premisa del diseño: mismo estado, mismas cabeceras y mismo cuerpo."""
    assert empty_pit["url"] != invalid_filter["url"]
    for key in ("status", "headers", "body"):
        assert empty_pit[key] == invalid_filter[key]
    assert empty_pit["status"] == 404


def test_ca07_sin_resultados_viene_de_una_plantilla_valida_y_es_empty(empty_pit):
    assert validate_url(empty_pit["url"]) == empty_pit["url"]
    outcome = classify_response(empty_pit["status"], empty_pit["body"].encode("utf-8"))
    assert outcome is Outcome.EMPTY


def test_ca07_filtro_invalido_no_sale_de_ninguna_plantilla(invalid_filter):
    """La URL real que dio 404 por filtro inválido se rechaza sin llamar a la API."""
    with pytest.raises(InvalidQueryError, match="session_key"):
        validate_url(invalid_filter["url"])


def test_ca07_el_cliente_no_puede_armar_el_filtro_invalido():
    with pytest.raises(InvalidQueryError, match=r"filtro no admitido \['session_key'\]"):
        build_url("meetings", session_key=9472)


# --- Plantillas de SPEC-001 §3 ----------------------------------------------------------


@pytest.mark.parametrize("endpoint", SESSION_ENDPOINTS)
def test_endpoints_por_sesion_se_piden_con_session_key(endpoint):
    assert build_url(endpoint, session_key=9472) == f"{BASE_URL}{endpoint}?session_key=9472"


def test_catalogos_por_temporada():
    assert build_url("meetings", year=2024) == f"{BASE_URL}meetings?year=2024"
    assert build_url("sessions", year=2024) == f"{BASE_URL}sessions?year=2024"


def test_descubrimiento_de_carreras_filtra_por_session_name():
    url = build_url("sessions", year=2024, session_name="Race")
    assert url == f"{BASE_URL}sessions?session_name=Race&year=2024"
    assert validate_url(url) == url


def test_los_enteros_aceptan_texto_numerico_y_dan_la_misma_url():
    assert build_url("laps", session_key="9472") == build_url("laps", session_key=9472)


@pytest.mark.parametrize(
    ("endpoint", "filters"),
    [
        ("meetings", {"session_key": 9472}),  # el caso medido en S1
        ("meetings", {"year": 2024, "session_key": 9472}),
        ("laps", {"year": 2024}),  # filtro de catálogo en un endpoint por sesión
        ("laps", {"session_key": 9472, "x": 1}),  # filtro inexistente
        ("laps", {}),  # falta el filtro obligatorio
        ("car_data", {"session_key": 9472}),  # fuera del alcance del MVP
        ("sessions", {"year": 2024, "country": "Italy"}),
        ("laps", {"session_key": "abc"}),
        ("laps", {"session_key": 0}),
        ("laps", {"session_key": -5}),
        ("laps", {"session_key": True}),
        ("laps", {"session_key": 94.5}),
        ("sessions", {"year": 2022}),  # OpenF1 ofrece datos desde 2023
        ("sessions", {"year": 2024, "session_name": " "}),
    ],
)
def test_consultas_fuera_de_plantilla_se_rechazan_antes_de_enviar(endpoint, filters):
    with pytest.raises(InvalidQueryError):
        build_url(endpoint, **filters)


@pytest.mark.parametrize(
    "url",
    [
        "https://otro-host.example/v1/pit?session_key=7787",
        "http://api.openf1.org/v1/pit?session_key=7787",
        f"{BASE_URL}pit?session_key=7787&x=1",
        f"{BASE_URL}pit?session_key=7787&session_key=7788",
        f"{BASE_URL}pit?session_key=07787",  # forma no canónica
        f"{BASE_URL}pit",
        f"{BASE_URL}meetings?session_key=9472",
    ],
)
def test_validate_url_rechaza_lo_que_build_url_no_armaria(url):
    with pytest.raises(InvalidQueryError):
        validate_url(url)


# --- Clasificación de respuestas (SPEC-001 §5) ------------------------------------------


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (404, b'{"detail":"No results found."}', Outcome.EMPTY),
        (404, b'{"detail": "No results found."}', Outcome.EMPTY),  # con espacios
        (200, b'[{"a": 1}]', Outcome.SUCCEEDED),
        (200, b"[]", Outcome.SUCCEEDED),  # 200 con lista vacía: record_count = 0
        (404, b'{"detail": "Not Found"}', Outcome.FAILED),  # otro 404 no es un vacío
        (404, b"<html>Not Found</html>", Outcome.FAILED),  # no JSON
        (200, b'{"detail": "No results found."}', Outcome.FAILED),  # estructura inesperada
        (200, b"no es json", Outcome.FAILED),
        (401, b"{}", Outcome.FAILED),
        (429, b'{"detail": "Rate limit"}', Outcome.FAILED),  # persistente: agotó intentos
        (500, b"", Outcome.FAILED),
    ],
)
def test_clasificacion_de_respuestas(status, body, expected):
    assert classify_response(status, body) is expected
