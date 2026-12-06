"""Plantillas de URL de OpenF1 y clasificación de respuestas (SPEC-001 v0.2, §3, §5 y CA-07).

Por qué existe: una consulta válida sin resultados y una con un filtro inválido responden
exactamente igual, HTTP 404 con ``{"detail": "No results found."}`` (medido en S1: el mismo
cuerpo de 30 bytes y las mismas cabeceras). La respuesta no permite distinguirlas, así que
la distinción se hace *antes* de enviar: el cliente sólo arma URLs desde estas plantillas y
rechaza cualquier otra consulta sin llamar a la API. Así, un 404 sobre una URL armada aquí
sólo puede significar "sin resultados".

Son funciones puras, sin entrada ni salida. No es el extractor (eso es S2).
"""

from __future__ import annotations

import json
from enum import StrEnum
from urllib.parse import parse_qsl, urlencode

BASE_URL = "https://api.openf1.org/v1/"
FIRST_SEASON = 2023  # OpenF1 ofrece datos históricos desde 2023

SESSION_ENDPOINTS = ("drivers", "laps", "stints", "pit", "race_control", "weather")

# endpoint -> (filtros obligatorios, filtros opcionales). SPEC-001 §3: los endpoints por
# sesión se piden con session_key; meetings y sessions son catálogos por temporada.
TEMPLATES: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    **{name: (frozenset({"session_key"}), frozenset()) for name in SESSION_ENDPOINTS},
    "meetings": (frozenset({"year"}), frozenset()),
    # El descubrimiento filtra por session_name (SPEC-001 §4, paso 3).
    "sessions": (frozenset({"year"}), frozenset({"session_name"})),
}
INTEGER_FILTERS = frozenset({"session_key", "year"})
NOT_FOUND_BODY = {"detail": "No results found."}


class InvalidQueryError(ValueError):
    """La consulta no sigue ninguna plantilla: no se envía a la API."""


class Outcome(StrEnum):
    """Estado de una extracción en el manifiesto (SPEC-001 §4, paso 7)."""

    SUCCEEDED = "SUCCEEDED"
    EMPTY = "EMPTY"
    FAILED = "FAILED"


def _normalize_filter(name: str, value: object) -> str:
    if name in INTEGER_FILTERS:
        text = str(value)
        if isinstance(value, bool) or not text.isdigit() or int(text) <= 0:
            raise InvalidQueryError(f"{name} debe ser un entero positivo, no {value!r}")
        if name == "year" and int(text) < FIRST_SEASON:
            raise InvalidQueryError(f"year debe ser {FIRST_SEASON} o posterior, no {text}")
        return str(int(text))
    if not isinstance(value, str) or not value.strip():
        raise InvalidQueryError(f"{name} debe ser un texto no vacío, no {value!r}")
    return value


def build_url(endpoint: str, **filters: object) -> str:
    """Arma la URL de una consulta que sigue una plantilla; si no, falla sin tocar la red."""
    if endpoint not in TEMPLATES:
        raise InvalidQueryError(f"Endpoint fuera de las plantillas: {endpoint!r}")
    required, optional = TEMPLATES[endpoint]
    problems = []
    if missing := required - filters.keys():
        problems.append(f"falta el filtro {sorted(missing)}")
    if unknown := filters.keys() - required - optional:
        # Es el caso medido en S1: meetings?session_key=N responde 404 como un vacío.
        problems.append(f"filtro no admitido {sorted(unknown)}")
    if problems:
        raise InvalidQueryError(f"{endpoint}: " + "; ".join(problems))
    query = {name: _normalize_filter(name, value) for name, value in filters.items()}
    return f"{BASE_URL}{endpoint}?{urlencode(sorted(query.items()))}"


def validate_url(url: str) -> str:
    """Devuelve ``url`` si es exactamente la que armaría ``build_url``; si no, falla."""
    if not url.startswith(BASE_URL):
        raise InvalidQueryError(f"URL fuera de {BASE_URL}: {url!r}")
    endpoint, _, query = url.removeprefix(BASE_URL).partition("?")
    filters = dict(parse_qsl(query, keep_blank_values=True))
    if build_url(endpoint, **filters) != url:
        raise InvalidQueryError(f"URL con forma no canónica: {url!r}")
    return url


def classify_response(status: int, body: bytes) -> Outcome:
    """Estado de una respuesta a una URL armada con ``build_url`` (SPEC-001 §5).

    Precondición: la URL salió de ``build_url``. Por eso un 404 "sin resultados" es un vacío
    y no un error de filtro. Los reintentos ante 429 o 5xx los resuelve quien llama: una
    respuesta que llega aquí con ese estado ya agotó los intentos y es ``FAILED``.
    """
    try:
        payload = json.loads(body)
    except ValueError:
        return Outcome.FAILED
    if status == 200 and isinstance(payload, list):
        return Outcome.SUCCEEDED  # una lista vacía es un 200 válido con record_count = 0
    if status == 404 and payload == NOT_FOUND_BODY:
        return Outcome.EMPTY
    return Outcome.FAILED
