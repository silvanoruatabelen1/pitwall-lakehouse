"""Tests offline del cliente de exploración (S1-CA-03, RNF-05)."""

import pytest
import requests

from exploration.openf1_client import MIN_INTERVAL_S, OpenF1Client, retry_delay, user_agent


class FakeResponse:
    def __init__(self, status, body=b"[]", headers=None):
        self.status_code, self.content, self.headers = status, body, headers or {}


class FakeSession:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses), []

    def get(self, url, headers, timeout):
        self.calls.append((url, headers))
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


class FakeTime:
    def __init__(self):
        self.now, self.sleeps = 1000.0, []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def make_client(tmp_path, session, fake, contact="contacto-de-prueba"):
    return OpenF1Client(tmp_path, contact, session, fake.sleep, fake.clock)


def test_cada_url_se_descarga_una_sola_vez(tmp_path):
    session, fake = FakeSession(FakeResponse(200, b'[{"a": 1}]')), FakeTime()
    first = make_client(tmp_path, session, fake).get("laps?session_key=1")
    second = make_client(tmp_path, session, fake).get("laps?session_key=1")
    assert len(session.calls) == 1
    assert first.body == second.body == b'[{"a": 1}]'


def test_variant_fuerza_otra_descarga(tmp_path):
    session, fake = FakeSession(FakeResponse(200), FakeResponse(200)), FakeTime()
    client = make_client(tmp_path, session, fake)
    client.get("laps?session_key=1")
    client.get("laps?session_key=1", variant="repro")
    assert len(session.calls) == 2


def test_intervalo_minimo_entre_procesos(tmp_path):
    session, fake = FakeSession(FakeResponse(200), FakeResponse(200)), FakeTime()
    make_client(tmp_path, session, fake).get("a?x=1")
    make_client(tmp_path, session, fake).get("b?x=1")
    assert MIN_INTERVAL_S >= 2.5
    assert fake.sleeps == [MIN_INTERVAL_S]


def test_429_respeta_retry_after_y_no_se_guarda(tmp_path):
    limited = FakeResponse(429, headers={"Retry-After": "7"})
    session, fake = FakeSession(limited, FakeResponse(200)), FakeTime()
    response = make_client(tmp_path, session, fake).get("laps?session_key=1")
    assert response.status == 200
    assert fake.sleeps[0] == 7


def test_401_no_se_guarda(tmp_path):
    session, fake = FakeSession(FakeResponse(401), FakeResponse(200)), FakeTime()
    client = make_client(tmp_path, session, fake)
    assert client.get("laps?session_key=1").status == 401
    assert client.get("laps?session_key=1").status == 200


def test_user_agent_incluye_el_contacto_y_no_se_persiste(tmp_path):
    session, fake = FakeSession(FakeResponse(200)), FakeTime()
    make_client(tmp_path, session, fake).get("laps?session_key=1")
    assert "contacto-de-prueba" in session.calls[0][1]["User-Agent"]
    stored = b"".join(path.read_bytes() for path in tmp_path.iterdir())
    assert b"contacto-de-prueba" not in stored


def test_sin_contacto_no_hay_solicitud(tmp_path):
    session = FakeSession(FakeResponse(200))
    with pytest.raises(ValueError, match="PITWALL_CONTACT"):
        make_client(tmp_path, session, FakeTime(), contact="").get("laps?session_key=1")
    assert session.calls == []
    with pytest.raises(ValueError):
        user_agent(None)


def test_error_de_red_se_reintenta(tmp_path):
    session = FakeSession(requests.ConnectionError("corte"), FakeResponse(200))
    fake = FakeTime()
    assert make_client(tmp_path, session, fake).get("laps?session_key=1").status == 200
    assert len(session.calls) == 2


def test_retry_after_excesivo_corta_en_lugar_de_insistir_antes(tmp_path):
    session = FakeSession(FakeResponse(429, headers={"Retry-After": "3600"}))
    fake = FakeTime()
    with pytest.raises(RuntimeError, match="Retry-After"):
        make_client(tmp_path, session, fake).get("laps?session_key=1")
    assert len(session.calls) == 1


def test_retry_delay_sin_cabecera_es_exponencial():
    assert [retry_delay({}, n, 0.0) for n in (1, 2, 3)] == [1, 2, 4]
