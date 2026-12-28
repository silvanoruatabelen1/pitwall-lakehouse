"""Planificación de la ingesta: funciones puras, sin red ni volumen (SPEC-001 §4 y §5).

Un *par* es lo que se extrae y se registra por separado: (endpoint, sesión) para los seis
endpoints por sesión y (endpoint, temporada) para los catálogos ``meetings`` y ``sessions``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from ingestion.manifest import Entry, empty_streak
from ingestion.openf1_urls import SESSION_ENDPOINTS, Outcome, build_url

LANDING_ROOT = "/Volumes/pitwall/raw/landing"
MANIFEST_PATH = f"{LANDING_ROOT}/_control/manifest.jsonl"

STABILIZATION = timedelta(hours=24)  # SPEC-001 §4.3: estable entre ~20 h y ~69 h (carrera 11436)
RETRY_WINDOW = timedelta(days=7)  # [propuesta sin medir] SPEC-001 §5
MAX_EMPTY_RUNS = 3
# Un 404 en estos endpoints no es un vacío legítimo: agotado el plazo es FAILED (SPEC-001 §5).
MANDATORY = frozenset({"sessions", "drivers", "laps", "stints"})
CATALOGS = ("meetings", "sessions")


@dataclass(frozen=True)
class Pair:
    endpoint: str
    season: int
    session_key: int | None = None
    # Fin de la sesión: fija el plazo de reintento de un EMPTY. No forma parte de la identidad.
    session_end: datetime | None = field(default=None, compare=False)

    @property
    def key(self) -> tuple[str, int, int | None]:
        return (self.endpoint, self.season, self.session_key)

    @property
    def url(self) -> str:
        if self.session_key is not None:
            return build_url(self.endpoint, session_key=self.session_key)
        if self.endpoint == "sessions":  # el descubrimiento sólo pide carreras (SPEC-001 §4.3)
            return build_url("sessions", year=self.season, session_name="Race")
        return build_url(self.endpoint, year=self.season)

    def landing_path(self, run_id: str) -> str:
        """Ruta de destino, siempre con el sufijo de la corrida: ninguna escritura pisa a otra.
        Auto Loader no vuelve a leer un archivo sobrescrito, así que Bronze quedaría
        desactualizado sin avisar. Silver se queda con la última extracción."""
        partition = f"endpoint={self.endpoint}/season={self.season}"
        if self.session_key is not None:
            partition += f"/session_key={self.session_key}"
        return f"{LANDING_ROOT}/openf1/{partition}/part-{run_id}.json.gz"


@dataclass(frozen=True)
class Race:
    session_key: int
    season: int
    date_end: datetime


def current_seasons(now: datetime) -> tuple[int, ...]:
    """Temporadas de una corrida programada: la del año en curso y, en enero, también la anterior.

    En enero puede quedar un par pendiente de diciembre (un `EMPTY` dentro de su plazo o un `FAILED`
    transitorio); a partir de febrero la temporada anterior ya no se vuelve a mirar. Cuesta una
    solicitud de descubrimiento más.
    """
    year = now.astimezone(UTC).year
    return (year - 1, year) if now.astimezone(UTC).month == 1 else (year,)


def parse_timestamp(text: str) -> datetime:
    """Fecha ISO 8601 a ``datetime`` con zona; sin zona se toma como UTC."""
    parsed = datetime.fromisoformat(text)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def discover_races(records: list[dict], now: datetime) -> tuple[list[Race], dict[int, str]]:
    """Carreras elegibles del catálogo ``sessions`` y el motivo de cada descarte.

    Elegible: ``session_name = 'Race'``, no cancelada y terminada hace al menos 24 h.
    """
    eligible: list[Race] = []
    rejected: dict[int, str] = {}
    for record in records:
        key = record.get("session_key")
        if not isinstance(key, int) or record.get("session_name") != "Race":
            continue
        if record.get("is_cancelled"):
            rejected[key] = "está cancelada"
        elif not record.get("date_end"):
            rejected[key] = "no trae date_end"
        elif now - (end := parse_timestamp(record["date_end"])) < STABILIZATION:
            rejected[key] = "terminó hace menos de 24 h"
        else:
            eligible.append(Race(key, int(record["year"]), end))
    return sorted(eligible, key=lambda race: race.date_end), rejected


def pairs_for(season: int, races: list[Race], endpoints: tuple[str, ...]) -> list[Pair]:
    """Pares de una temporada: ``meetings`` y luego cada carrera en orden de fecha.

    El catálogo ``sessions`` no está acá: es el descubrimiento y lo resuelve ``run`` antes.
    """
    pairs = [Pair("meetings", season)] if "meetings" in endpoints else []
    for race in races:
        pairs += [
            Pair(name, season, race.session_key, race.date_end)
            for name in SESSION_ENDPOINTS
            if name in endpoints
        ]
    return pairs


def retry_exhausted(session_end: datetime | None, streak: int, at: datetime) -> bool:
    """¿Se agotó el reintento de un "sin resultados"? A las 3 corridas o a los 7 días del fin
    de la sesión, lo que ocurra primero. Un catálogo no tiene sesión: sólo cuentan las corridas."""
    if streak >= MAX_EMPTY_RUNS:
        return True
    return session_end is not None and at >= session_end + RETRY_WINDOW


def is_pending(
    pair: Pair,
    history: list[Entry],
    force: bool = False,
    catalog_changed_at: datetime | None = None,
) -> bool:
    """SPEC-001 §4 paso 4: ¿hay que llamar a la API para este par?

    - ``force``, o ningún intento previo: sí.
    - ``SUCCEEDED``: no, salvo que sea ``meetings`` y el catálogo ``sessions`` haya cambiado
      después de extraerlo (apareció una sesión nueva: ``catalog_changed_at``).
    - ``EMPTY``: sí mientras dure el plazo de reintento; luego queda confirmado y no.
    - ``FAILED``: siempre.
    """
    if force or not history:
        return True
    last = history[-1]
    if last.status == Outcome.SUCCEEDED:
        return catalog_changed_at is not None and parse_timestamp(last.extracted_at) < (
            catalog_changed_at
        )
    if last.status == Outcome.EMPTY:
        return not retry_exhausted(
            pair.session_end, empty_streak(history), parse_timestamp(last.extracted_at)
        )
    return True


def outcome_for_empty(pair: Pair, history: list[Entry], now: datetime) -> Outcome:
    """Estado a registrar ante un 404 "sin resultados" (SPEC-001 §5).

    Dentro del plazo es ``EMPTY``. Con el plazo agotado, ``FAILED`` en los endpoints
    obligatorios y ``EMPTY`` confirmado en los demás.
    """
    if retry_exhausted(pair.session_end, empty_streak(history) + 1, now):
        return Outcome.FAILED if pair.endpoint in MANDATORY else Outcome.EMPTY
    return Outcome.EMPTY
