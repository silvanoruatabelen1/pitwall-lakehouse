"""Dobles de prueba del extractor: sin red ni Databricks (CLAUDE.md, tests con mocks).

También la fixture `spark` de los tests marcados `spark` (Silver): un Spark local con datos
sintéticos, tampoco toca Databricks.
"""

import json
import os
import shutil
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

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


def _java_available() -> bool:
    if shutil.which("java"):
        return True
    home = os.environ.get("JAVA_HOME")
    return bool(home) and any((Path(home) / "bin" / n).exists() for n in ("java", "java.exe"))


@pytest.fixture(scope="session")
def spark():
    """Spark local para probar las transformaciones de Silver.

    Sin Java o sin PySpark el test se omite; en CI `REQUIRE_SPARK=1` lo convierte en falla para
    que una omisión no deje pasar un job verde sin haber probado nada.
    """
    required = os.environ.get("REQUIRE_SPARK") == "1"
    try:
        from pyspark.sql import SparkSession
    except ImportError:
        if required:
            pytest.fail("REQUIRE_SPARK=1 y PySpark no está instalado")
        pytest.skip("PySpark no está instalado (extra `spark`)")
    if not _java_available():
        if required:
            pytest.fail("REQUIRE_SPARK=1 y no hay Java (JAVA_HOME o java en el PATH)")
        pytest.skip("No hay Java: PySpark 4 necesita JDK 17 o 21")
    # Los workers de Python se lanzan con el intérprete del entorno y no con un alias del sistema.
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
    session = (
        SparkSession.builder.master("local[2]")
        .appName("pitwall-tests")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
    yield session
    session.stop()
