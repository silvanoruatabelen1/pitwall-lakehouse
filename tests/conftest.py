"""Dobles de prueba del extractor: sin red ni Databricks (CLAUDE.md, tests con mocks)."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from ingestion.client import OpenF1Client

CONTACT = "https://example.test/repo"
NOT_FOUND = json.dumps({"detail": "No results found."}).encode()


class FakeResponse:
    def __init__(self, status=200, body=b"[]", headers=None):
        self.status_code, self.content, self.headers = status, body, headers or {}


def ok(records) -> FakeResponse:
    return FakeResponse(200, json.dumps(records).encode())


def not_found() -> FakeResponse:
    return FakeResponse(404, NOT_FOUND)


class FakeSession:
    """Responde por URL con una cola de respuestas; una URL no prevista es un error de la prueba."""

    def __init__(self, routes=None, fake_time=None):
        self.routes = {url: list(queue) for url, queue in (routes or {}).items()}
        self.calls: list[str] = []
        self.times: list[float] = []  # instante de cada solicitud, si se da un reloj falso
        self.fake_time = fake_time

    def get(self, url, headers, timeout):
        self.calls.append(url)
        if self.fake_time:
            self.times.append(self.fake_time.now)
        assert url in self.routes, f"llamada inesperada a la API: {url}"
        queue = self.routes[url]
        result = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(result, BaseException):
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


class FakeStore:
    """Volumen en memoria. ``fail_on`` hace fallar la escritura de las rutas que lo contienen."""

    def __init__(self, fail_on=None):
        self.files: dict[str, bytes] = {}
        self.writes: list[str] = []
        self.fail_on = fail_on
        self.checked = False

    def check(self):
        self.checked = True

    def read_bytes(self, path):
        return self.files.get(path)

    def write_bytes(self, path, data):
        if self.fail_on and self.fail_on in path:
            raise OSError("falla simulada")
        self.files[path] = data
        self.writes.append(path)


def make_client(session, fake_time=None, jitter=0.0):
    fake_time = fake_time or FakeTime()
    return OpenF1Client(
        contact=CONTACT,
        session=session,
        sleep=fake_time.sleep,
        clock=fake_time.clock,
        jitter=lambda: jitter,
    )


@pytest.fixture
def fake_time():
    return FakeTime()


@pytest.fixture
def store():
    return FakeStore()


NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


def session_record(key, name="Race", year=2024, end=None, cancelled=False):
    end = end or NOW - timedelta(days=300)
    return {
        "session_key": key,
        "session_name": name,
        "year": year,
        "date_end": end.isoformat(),
        "is_cancelled": cancelled,
    }
