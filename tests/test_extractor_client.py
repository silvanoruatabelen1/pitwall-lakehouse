"""Cliente del extractor: ritmo, backoff y User-Agent (SPEC-001 §4.5, CA-03, RNF-05), sin red."""

import pytest
import requests
from conftest import CONTACT, FakeResponse, FakeSession, FakeTime, make_client, not_found, ok

from ingestion.client import (
    MAX_ATTEMPTS,
    MIN_INTERVAL_S,
    OpenF1Client,
    backoff_delay,
    retry_after_seconds,
    user_agent,
)
from ingestion.openf1_urls import InvalidQueryError, build_url

URL = build_url("laps", session_key=9158)
OTHER = build_url("drivers", session_key=9158)


def test_429_reintenta_con_espera_creciente_y_termina_bien():
    # CA-03: cuatro 429 y luego 200. Lo que ve la API es la separación entre solicitudes: el
    # backoff (1, 2, 4 y 8 s) crece, con el intervalo mínimo de 2,5 s como piso.
    fake = FakeTime()
    session = FakeSession({URL: [FakeResponse(429)] * 4 + [ok([{"a": 1}])]}, fake)
    result = make_client(session, fake).get(URL)
    assert (result.status, result.attempts) == (200, 5)
    gaps = [b - a for a, b in zip(session.times, session.times[1:], strict=False)]
    assert gaps == [2.5, 2.5, 4.0, 8.0]


def test_5xx_tambien_se_reintenta():
    session = FakeSession({URL: [FakeResponse(503), FakeResponse(500), ok([])]})
    result = make_client(session).get(URL)
    assert (result.status, result.attempts) == (200, 3)


def test_se_rinde_tras_el_maximo_de_intentos_y_devuelve_el_ultimo_estado():
    session = FakeSession({URL: [FakeResponse(429, b"slow down")]})
    result = make_client(session).get(URL)
    assert (result.status, result.attempts, result.body) == (429, MAX_ATTEMPTS, b"slow down")
    assert len(session.calls) == MAX_ATTEMPTS


def test_404_no_se_reintenta():
    session = FakeSession({URL: [not_found()]})
    result = make_client(session).get(URL)
    assert (result.status, result.attempts) == (404, 1)
    assert len(session.calls) == 1


def test_otro_4xx_no_se_reintenta():
    session = FakeSession({URL: [FakeResponse(422, b"{}")]})
    assert make_client(session).get(URL).attempts == 1


def test_error_de_red_se_reintenta_y_si_persiste_no_hay_estado_http():
    session = FakeSession({URL: [requests.ConnectionError("boom")]})
    result = make_client(session).get(URL)
    assert (result.status, result.attempts, result.error) == (0, MAX_ATTEMPTS, "ConnectionError")


def test_retry_after_se_respeta_si_es_mayor_que_el_backoff():
    session = FakeSession({URL: [FakeResponse(429, headers={"Retry-After": "30"}), ok([])]})
    fake = FakeTime()
    make_client(session, fake).get(URL)
    assert fake.sleeps == [30.0]


def test_retry_after_enorme_no_se_espera_y_la_solicitud_falla():
    session = FakeSession({URL: [FakeResponse(429, headers={"Retry-After": "3600"})]})
    fake = FakeTime()
    result = make_client(session, fake).get(URL)
    assert (result.status, result.attempts, fake.sleeps) == (429, 1, [])


def test_intervalo_minimo_entre_solicitudes_consecutivas():
    fake = FakeTime()
    session = FakeSession({URL: [ok([])], OTHER: [ok([])]}, fake)
    client = make_client(session, fake)
    client.get(URL)
    client.get(OTHER)
    assert fake.sleeps == [MIN_INTERVAL_S]
    assert session.times[1] - session.times[0] == MIN_INTERVAL_S


def test_el_intervalo_cuenta_desde_el_inicio_de_la_solicitud_anterior():
    session = FakeSession({URL: [ok([])], OTHER: [ok([])]})
    fake = FakeTime()
    client = make_client(session, fake)
    client.get(URL)
    fake.now += 1.0  # ya pasó 1 s de procesamiento: falta menos
    client.get(OTHER)
    assert fake.sleeps == [MIN_INTERVAL_S - 1.0]


def test_backoff_exponencial_con_jitter():
    assert [backoff_delay(n, 0.0) for n in (1, 2, 3, 4)] == [1.0, 2.0, 4.0, 8.0]
    assert backoff_delay(2, 0.5) == 2.5
    assert backoff_delay(1, 0.0, retry_after=10) == 10


@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"Retry-After": "7"}, 7.0),
        ({"retry-after": "7"}, 7.0),
        ({}, None),
        ({"Retry-After": "x"}, None),
    ],
)
def test_retry_after_solo_en_segundos(headers, expected):
    assert retry_after_seconds(headers) == expected


def test_una_url_fuera_de_las_plantillas_no_llega_a_la_red():
    session = FakeSession()
    client = make_client(session)
    with pytest.raises(InvalidQueryError):
        client.get("https://api.openf1.org/v1/meetings?session_key=9158")
    with pytest.raises(InvalidQueryError):
        client.get("https://otro.dominio/v1/laps?session_key=9158")
    assert session.calls == [] and client.request_count == 0


def test_user_agent_lleva_la_url_del_repositorio():
    session = FakeSession({URL: [ok([])]})
    client = make_client(session)
    assert CONTACT in client.headers["User-Agent"]
    assert client.headers["User-Agent"].startswith("pitwall-lakehouse-extractor/")


@pytest.mark.parametrize("contact", [None, "", "  ", "alguien@correo.com", "http://sin-tls"])
def test_sin_url_https_de_contacto_no_hay_cliente(contact):
    with pytest.raises(ValueError, match="PITWALL_CONTACT"):
        user_agent(contact)


def test_contacto_desde_la_variable_de_entorno(monkeypatch):
    monkeypatch.setenv("PITWALL_CONTACT", CONTACT)
    assert CONTACT in OpenF1Client(session=FakeSession()).headers["User-Agent"]


def test_cuenta_las_solicitudes_incluidos_los_reintentos():
    client = make_client(FakeSession({URL: [FakeResponse(500), ok([])]}))
    client.get(URL)
    assert client.request_count == 2
