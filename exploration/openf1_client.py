"""Cliente HTTP de exploración: secuencial, con intervalo mínimo y caché en disco.

Cada URL se descarga una sola vez. La única excepción es explícita: pedir una ``variant``
distinta (prueba de reproducibilidad y snapshots), que ocupa su propia entrada de caché.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests

BASE_URL = "https://api.openf1.org/v1/"
CACHE_DIR = Path(".cache/openf1")
CONTACT_VAR = "PITWALL_CONTACT"
MIN_INTERVAL_S = 2.5
MAX_ATTEMPTS = 5
MAX_WAIT_S = 120
# 200 y 404 ("sin resultados") son respuestas estables; el resto se vuelve a pedir.
CACHEABLE = (200, 404)


@dataclass(frozen=True)
class Response:
    url: str
    status: int
    headers: dict[str, str]
    body: bytes
    fetched_at: str
    elapsed_s: float


def user_agent(contact: str | None) -> str:
    """User-Agent identificable (RNF-05). Sin contacto no se hace ninguna solicitud."""
    if not contact or not contact.strip():
        raise ValueError(f"Definí la variable de entorno {CONTACT_VAR} antes de llamar a la API")
    return f"pitwall-lakehouse-exploration/0.1 (contact: {contact.strip()})"


def retry_delay(headers: dict[str, str], attempt: int, jitter: float) -> float:
    """``Retry-After`` en segundos si viene; si no, backoff exponencial con jitter."""
    value = {k.lower(): v for k, v in headers.items()}.get("retry-after", "")
    if value.strip().isdigit():
        return float(value)
    return 2 ** (attempt - 1) + jitter


def _write_atomic(path: Path, content: bytes) -> None:
    """Un corte a mitad de escritura no deja un archivo truncado con el nombre final."""
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(content)
    os.replace(temporary, path)


class OpenF1Client:
    def __init__(
        self,
        cache_dir: Path = CACHE_DIR,
        contact: str | None = None,
        session: Any = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.cache_dir = cache_dir
        self.contact = contact if contact is not None else os.environ.get(CONTACT_VAR)
        self.session = session or requests.Session()
        self.sleep = sleep
        self.clock = clock

    def get(self, query: str, variant: str = "") -> Response:
        """Respuesta de ``endpoint?filtros``, desde la caché si ya se descargó."""
        url = BASE_URL + query
        key = hashlib.sha256(f"{url}#{variant}".encode()).hexdigest()[:20]
        meta_path = self.cache_dir / f"{key}.meta.json"
        body_path = self.cache_dir / f"{key}.body"
        if meta_path.exists() and body_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            return Response(body=body_path.read_bytes(), **meta)
        response = self._download(url)
        if response.status in CACHEABLE:
            _write_atomic(body_path, response.body)
            meta = {k: v for k, v in response.__dict__.items() if k != "body"}
            _write_atomic(meta_path, json.dumps(meta, indent=1).encode("utf-8"))
        return response

    def _download(self, url: str) -> Response:
        agent = user_agent(self.contact)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._throttle()
            started = self.clock()
            try:
                raw = self.session.get(url, headers={"User-Agent": agent}, timeout=60)
            except requests.RequestException as error:
                if attempt == MAX_ATTEMPTS:
                    raise RuntimeError(f"Error de red tras {attempt} intentos: {url}") from error
                self.sleep(retry_delay({}, attempt, random.random()))
                continue
            response = Response(
                url=url,
                status=raw.status_code,
                headers=dict(raw.headers),
                body=raw.content,
                fetched_at=datetime.now(UTC).isoformat(timespec="seconds"),
                elapsed_s=round(self.clock() - started, 3),
            )
            self._log(response, attempt)
            if response.status != 429 and response.status < 500:
                return response
            if attempt < MAX_ATTEMPTS:
                delay = retry_delay(response.headers, attempt, random.random())
                if delay > MAX_WAIT_S:
                    # Reintentar antes de lo pedido sería no respetar a la fuente (RNF-05).
                    raise RuntimeError(f"Retry-After de {delay:.0f} s: volver a correr luego")
                self.sleep(delay)
        raise RuntimeError(f"HTTP {response.status} tras {MAX_ATTEMPTS} intentos: {url}")

    def _throttle(self) -> None:
        """Respeta el intervalo también entre procesos: la marca vive en disco."""
        stamp = self.cache_dir / "_last_request"
        if stamp.exists():
            wait = float(stamp.read_text()) + MIN_INTERVAL_S - self.clock()
            if wait > 0:
                self.sleep(wait)
        stamp.write_text(str(self.clock()))

    def _log(self, response: Response, attempt: int) -> None:
        entry = {k: v for k, v in response.__dict__.items() if k != "body"}
        entry |= {"attempt": attempt, "bytes": len(response.body)}
        with (self.cache_dir / "_requests.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")
