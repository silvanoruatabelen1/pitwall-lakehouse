"""Manifiesto de control (SPEC-001 §3 y §4 paso 7): JSON Lines, una línea por intento.

Es un registro de sólo agregado: la última línea de cada par dice cómo quedó, y las anteriores
sirven para contar reintentos (``EMPTY`` consecutivos). Se reescribe entero en cada corrida
porque un archivo de un volumen se sube completo (no se puede agregar al final).

``sha256`` es el del cuerpo crudo de la respuesta (el contrato de S1 midió que dos descargas
iguales dan el mismo hash) y ``bytes`` el tamaño del archivo gzip subido.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict, dataclass

from ingestion.openf1_urls import Outcome

Key = tuple[str, int, int | None]  # (endpoint, season, session_key); catálogos: session_key=None
EXHAUSTED_REASON = "sin resultados tras el plazo de reintento"


class ManifestError(ValueError):
    """El manifiesto del volumen no se puede leer: la corrida se detiene."""


@dataclass(frozen=True)
class Entry:
    season: int
    endpoint: str
    session_key: int | None
    status: Outcome
    record_count: int
    bytes: int
    sha256: str | None
    path: str | None
    extracted_at: str  # ISO 8601 en UTC
    api_url: str
    run_id: str
    reason: str | None = None

    @property
    def key(self) -> Key:
        return (self.endpoint, self.season, self.session_key)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, separators=(",", ":"))


def parse_manifest(text: str) -> list[Entry]:
    """Entradas en el orden del archivo. Una línea corrupta detiene la corrida: ignorarla
    haría pasar por nuevo un par ya extraído y volvería a llamar a la API."""
    entries = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            data = json.loads(line)
            entries.append(Entry(**{**data, "status": Outcome(data["status"])}))
        except (ValueError, TypeError, KeyError) as exc:
            raise ManifestError(f"Manifiesto corrupto en la línea {number}: {exc}") from exc
    return entries


def dump_manifest(entries: list[Entry]) -> str:
    return "".join(entry.to_json() + "\n" for entry in entries)


def history_by_key(entries: list[Entry]) -> dict[Key, list[Entry]]:
    grouped: dict[Key, list[Entry]] = defaultdict(list)
    for entry in entries:
        grouped[entry.key].append(entry)
    return grouped


def last_success(history: list[Entry]) -> Entry | None:
    return next((e for e in reversed(history) if e.status == Outcome.SUCCEEDED), None)


def _is_no_results(entry: Entry) -> bool:
    return entry.status == Outcome.EMPTY or (
        entry.status == Outcome.FAILED and entry.reason == EXHAUSTED_REASON
    )


def empty_streak(history: list[Entry]) -> int:
    """Cuántos intentos seguidos terminaron en "sin resultados" al final del historial.

    Cuenta los ``EMPTY`` y los ``FAILED`` por plazo agotado: el segundo es el mismo 404 de
    siempre, sólo que en un endpoint obligatorio; si cortara la racha, el contador arrancaría
    de cero en cada corrida.
    """
    count = 0
    for entry in reversed(history):
        if not _is_no_results(entry):
            break
        count += 1
    return count
