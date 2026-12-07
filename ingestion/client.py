"""Cliente HTTP de OpenF1 para el extractor (SPEC-001 §4 paso 5, §6 y RNF-05).

Reglas que cumple, todas con tests sin red:
- Secuencial, con un intervalo mínimo de 2,5 s entre solicitudes (también entre reintentos).
- Ante 429, 5xx o un error de red reintenta con backoff exponencial y jitter, hasta 5 intentos.
  Un 404 no se reintenta: lo clasifica quien llama (``openf1_urls.classify_response``).
- Sólo envía URL que sigan las plantillas de ``openf1_urls``: una URL ajena falla antes de la red.
- User-Agent con la URL del repositorio, que llega por la variable ``PITWALL_CONTACT``.

La espera, el reloj y el jitter se inyectan para probar la lógica sin esperar de verdad.
"""

from __future__ import annotations

import os
import random
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import requests

from ingestion.openf1_urls import validate_url

CONTACT_VAR = "PITWALL_CONTACT"
MIN_INTERVAL_S = 2.5
MAX_ATTEMPTS = 5
BACKOFF_BASE_S = 1.0
MAX_WAIT_S = 120.0  # un Retry-After mayor no se espera: la corrida falla y se reintenta luego
TIMEOUT_S = 60


@dataclass(frozen=True)
class ApiResult:
    """Última respuesta obtenida para una URL. ``status`` es 0 si no hubo respuesta HTTP."""

    url: str
    status: int
    body: bytes
    attempts: int
    duration_ms: int
    error: str | None = None


def user_agent(contact: str | None) -> str:
    """User-Agent identificable (RNF-05). Exige una URL: un correo sería un dato personal."""
    value = (contact or "").strip()
    if not value.startswith("https://"):
        raise ValueError(
            f"Definí {CONTACT_VAR} con la URL https del repositorio antes de llamar a la API"
        )
    return f"pitwall-lakehouse-extractor/0.1 (+{value})"


def backoff_delay(attempt: int, jitter: float, retry_after: float | None = None) -> float:
    """Espera antes del intento ``attempt + 1``: 1 s, 2 s, 4 s... más jitter (0 a 1 s).

    Si el servidor pidió esperar más con ``Retry-After``, se respeta ese valor.
    """
    delay = BACKOFF_BASE_S * 2 ** (attempt - 1) + jitter
    return delay if retry_after is None else max(delay, retry_after)


def retry_after_seconds(headers: Mapping[str, str]) -> float | None:
    """``Retry-After`` en segundos; la forma de fecha HTTP no se interpreta."""
    value = {k.lower(): v for k, v in headers.items()}.get("retry-after", "").strip()
    return float(value) if value.isdigit() else None


def is_retryable(status: int) -> bool:
    return status == 0 or status == 429 or status >= 500


class OpenF1Client:
    def __init__(
        self,
        contact: str | None = None,
        session: Any = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        jitter: Callable[[], float] = random.random,
    ) -> None:
        contact = contact if contact is not None else os.environ.get(CONTACT_VAR)
        self.headers = {"User-Agent": user_agent(contact)}
        self.session = session or requests.Session()
        self.sleep, self.clock, self.jitter = sleep, clock, jitter
        self._last_request: float | None = None
        self.request_count = 0  # solicitudes HTTP enviadas, reintentos incluidos

    def get(self, url: str) -> ApiResult:
        validate_url(url)  # una URL fuera de las plantillas nunca llega a la red
        started = self.clock()
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._throttle()
            status, body, headers, error = self._request(url)
            if not is_retryable(status) or attempt == MAX_ATTEMPTS:
                break
            wait = backoff_delay(attempt, self.jitter(), retry_after_seconds(headers))
            if wait > MAX_WAIT_S:
                break
            self.sleep(wait)
        return ApiResult(url, status, body, attempt, round((self.clock() - started) * 1000), error)

    def _request(self, url: str) -> tuple[int, bytes, Mapping[str, str], str | None]:
        self.request_count += 1
        try:
            raw = self.session.get(url, headers=self.headers, timeout=TIMEOUT_S)
        except requests.RequestException as exc:
            return 0, b"", {}, type(exc).__name__
        return raw.status_code, raw.content, raw.headers, None

    def _throttle(self) -> None:
        """Deja pasar al menos ``MIN_INTERVAL_S`` desde la solicitud anterior."""
        if self._last_request is not None:
            wait = self._last_request + MIN_INTERVAL_S - self.clock()
            if wait > 0:
                self.sleep(wait)
        self._last_request = self.clock()
