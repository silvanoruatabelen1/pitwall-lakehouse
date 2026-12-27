"""Extractor de OpenF1 hacia el volumen de landing (SPEC-001 §4).

    python -m ingestion.run --seasons 2024 --session-keys 9999 --endpoints laps --dry-run

Variables de entorno: ``PITWALL_CONTACT`` (URL del repositorio, va en el User-Agent) y las
credenciales de Databricks, que resuelve el SDK (``DATABRICKS_HOST`` y ``DATABRICKS_TOKEN`` en
Actions; el perfil de la CLI en local).

Códigos de salida: 0 todo bien, 1 hubo pares ``FAILED`` transitorios (429, 5xx, timeout), 2 uso o
configuración incorrectos. Un par ``FAILED`` por plazo de reintento agotado (``EXHAUSTED_REASON``)
no cuenta: se informa en el resumen y con una advertencia de Actions, y la corrida termina en 0
(SPEC-002 §8). Si existe ``GITHUB_OUTPUT`` se escriben ahí ``session_files``, ``failed`` y
``failed_deadline`` para que el workflow decida si dispara el job.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from ingestion.client import ApiResult, OpenF1Client
from ingestion.extract import from_jsonl_gz, parse_records, sha256_hex, to_jsonl_gz
from ingestion.manifest import (
    EXHAUSTED_REASON,
    Entry,
    Key,
    ManifestError,
    dump_manifest,
    history_by_key,
    last_success,
    parse_manifest,
)
from ingestion.openf1_urls import SESSION_ENDPOINTS, Outcome, classify_response
from ingestion.plan import (
    MANIFEST_PATH,
    Pair,
    Race,
    current_seasons,
    discover_races,
    is_pending,
    outcome_for_empty,
    pairs_for,
    parse_timestamp,
)
from ingestion.store import DatabricksVolume, Store, StoreError

ENDPOINT_CHOICES = (*SESSION_ENDPOINTS, "meetings")  # `sessions` se descubre siempre
REASON_MAX_CHARS = 200
# Clave del resumen para un FAILED por plazo agotado: no es una falla de la corrida.
DEADLINE_KEY = "FAILED_PLAZO_AGOTADO"


class UsageError(Exception):
    """Pedido que no se puede cumplir; se informa y se sale sin extraer nada."""


@dataclass(frozen=True)
class Options:
    seasons: tuple[int, ...]
    endpoints: tuple[str, ...] = ENDPOINT_CHOICES
    session_keys: tuple[int, ...] = ()
    dry_run: bool = False
    force: bool = False


@dataclass(frozen=True)
class Extraction:
    """Resultado de pedir un par a la API, ya clasificado."""

    pair: Pair
    result: ApiResult
    status: Outcome
    records: list[dict] | None
    reason: str | None


def emit(event: dict) -> None:
    """Un evento por línea de log, en JSON (SPEC-001 §6)."""
    print(json.dumps(event, ensure_ascii=False), flush=True)


def describe_failure(result: ApiResult) -> str:
    if result.error:
        return f"sin respuesta HTTP tras {result.attempts} intentos ({result.error})"
    body = result.body.decode("utf-8", errors="replace").strip()[:REASON_MAX_CHARS]
    return f"HTTP {result.status} tras {result.attempts} intento(s): {body}"


def fetch(pair: Pair, client: OpenF1Client, history: list[Entry], now: datetime) -> Extraction:
    """Pide el par a la API y lo clasifica (SPEC-001 §5). No escribe nada."""
    result = client.get(pair.url)
    status = classify_response(result.status, result.body)
    if status == Outcome.SUCCEEDED:
        try:
            return Extraction(pair, result, status, parse_records(result.body), None)
        except ValueError as exc:
            return Extraction(pair, result, Outcome.FAILED, None, f"estructura inesperada: {exc}")
    if status == Outcome.EMPTY:
        final = outcome_for_empty(pair, history, now)
        reason = EXHAUSTED_REASON if final == Outcome.FAILED else None
        return Extraction(pair, result, final, None, reason)
    return Extraction(pair, result, status, None, describe_failure(result))


def persist(extraction: Extraction, store: Store, run_id: str, now: datetime) -> Entry:
    """Sube el archivo si hay datos y arma la línea del manifiesto.

    Una subida fallida deja el par en ``FAILED`` sin ruta: el archivo no cuenta como exitoso.
    """
    pair, result = extraction.pair, extraction.result
    status, reason, path, size = extraction.status, extraction.reason, None, 0
    count = len(extraction.records or [])
    if status == Outcome.SUCCEEDED and count > 0:
        data = to_jsonl_gz(extraction.records or [])
        target = pair.landing_path(run_id)
        try:
            store.write_bytes(target, data)
            path, size = target, len(data)
        except Exception as exc:  # el mensaje del SDK puede traer el host: sólo el tipo
            status, reason, count = Outcome.FAILED, f"falla al subir ({type(exc).__name__})", 0
    return Entry(
        season=pair.season,
        endpoint=pair.endpoint,
        session_key=pair.session_key,
        status=status,
        record_count=count,
        bytes=size,
        sha256=sha256_hex(result.body) if status == Outcome.SUCCEEDED else None,
        path=path,
        extracted_at=now.isoformat(timespec="seconds"),
        api_url=pair.url,
        run_id=run_id,
        reason=reason,
    )


class Run:
    """Estado de una corrida: el manifiesto en memoria y los contadores del resumen."""

    def __init__(
        self,
        options: Options,
        client: OpenF1Client,
        store: Store,
        run_id: str,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.options, self.client, self.store, self.run_id = options, client, store, run_id
        self.clock = clock
        self.entries: list[Entry] = []
        self.history: dict[Key, list[Entry]] = {}
        self.written: list[Entry] = []
        self.counts: Counter[str] = Counter()

    # --- manifiesto -------------------------------------------------------------------------
    def load_manifest(self) -> None:
        raw = self.store.read_bytes(MANIFEST_PATH)
        self.entries = parse_manifest(raw.decode("utf-8")) if raw else []
        self.history = history_by_key(self.entries)

    def record(self, entry: Entry, result: ApiResult) -> None:
        self.entries.append(entry)
        self.written.append(entry)
        self.history.setdefault(entry.key, []).append(entry)
        deadline = entry.status == Outcome.FAILED and entry.reason == EXHAUSTED_REASON
        self.counts[DEADLINE_KEY if deadline else entry.status] += 1
        if deadline:
            # Anotación de Actions: queda visible en el resumen de la corrida sin hacerla fallar.
            print(
                f"::warning title=Plazo de reintento agotado::{entry.endpoint} "
                f"temporada {entry.season} sesión {entry.session_key}: {EXHAUSTED_REASON}",
                flush=True,
            )
        emit(
            {
                "event": "pair",
                "season": entry.season,
                "session_key": entry.session_key,
                "endpoint": entry.endpoint,
                "status": entry.status,
                "record_count": entry.record_count,
                "duration_ms": result.duration_ms,
                "attempts": result.attempts,
                "path": entry.path,
                "reason": entry.reason,
            }
        )

    def save_manifest(self) -> None:
        """Sube el manifiesto completo. Se llama siempre al terminar, incluso tras una falla o
        una interrupción, para no perder los pares ya extraídos (SPEC-001 §4 paso 8)."""
        if self.options.dry_run or not self.written:
            return
        self.store.write_bytes(MANIFEST_PATH, dump_manifest(self.entries).encode("utf-8"))
        emit({"event": "manifest", "path": MANIFEST_PATH, "new_lines": len(self.written)})

    # --- descubrimiento ---------------------------------------------------------------------
    def discover(self, season: int) -> list[dict] | None:
        """Registros del catálogo ``sessions`` de la temporada, o ``None`` si falló.

        Con ``--session-keys`` y el catálogo ya extraído se lee del volumen y no se llama a la API:
        así reejecutar una carrera concreta no genera tráfico. Sin ``--session-keys`` hay una
        solicitud por temporada, porque no hay otra forma de enterarse de una sesión nueva.
        """
        pair = Pair("sessions", season)
        history = self.history.get(pair.key, [])
        known = last_success(history)
        stored = self._read_catalog(known) if known else None
        if stored is not None and self.options.session_keys and not self.options.force:
            return stored
        extraction = fetch(pair, self.client, history, self.clock())
        # "Sin cambios" exige además que el archivo siga en el volumen: si el manifiesto dice
        # SUCCEEDED pero el archivo no está, se vuelve a escribir en lugar de darlo por bueno.
        unchanged = (
            known is not None
            and stored is not None
            and extraction.status == Outcome.SUCCEEDED
            and known.sha256 == sha256_hex(extraction.result.body)
            and not self.options.force
        )
        if unchanged:
            emit({"event": "catalog_unchanged", "endpoint": "sessions", "season": season})
        elif self.options.dry_run and extraction.status == Outcome.SUCCEEDED:
            self._plan(pair)
        elif self.options.dry_run:
            self.counts[Outcome.FAILED] += 1
            emit({"event": "discovery_failed", "season": season, "reason": extraction.reason})
        else:
            entry = persist(extraction, self.store, self.run_id, self.clock())
            self.record(entry, extraction.result)
        return extraction.records if extraction.status == Outcome.SUCCEEDED else None

    def _read_catalog(self, entry: Entry) -> list[dict] | None:
        if entry.path is None:  # catálogo vacío: SUCCEEDED sin archivo
            return []
        data = self.store.read_bytes(entry.path)
        try:
            return None if data is None else from_jsonl_gz(data)
        except (OSError, ValueError):  # archivo ilegible: se vuelve a pedir a la API
            return None

    def choose_races(self, catalogs: dict[int, list[dict]]) -> dict[int, list[Race]]:
        """Carreras a extraer por temporada. Las ``--session-keys`` se validan contra todas las
        temporadas juntas: una clave válida de otra temporada no es un error."""
        now = self.clock()
        found = {season: discover_races(records, now) for season, records in catalogs.items()}
        keys = self.options.session_keys
        eligible = {race.session_key for races, _ in found.values() for race in races}
        for key in keys:
            if key not in eligible:
                why = next(
                    (rejected[key] for _, rejected in found.values() if key in rejected),
                    "no es una carrera de las temporadas pedidas",
                )
                raise UsageError(f"session_key {key}: {why}")
        return {
            season: [r for r in races if not keys or r.session_key in keys]
            for season, (races, _) in found.items()
        }

    # --- extracción -------------------------------------------------------------------------
    def process(self, pair: Pair) -> None:
        history = self.history.get(pair.key, [])
        catalog_changed_at = self._catalog_changed_at(pair)
        if not is_pending(pair, history, self.options.force, catalog_changed_at):
            self.counts["omitidos_ya_extraidos"] += 1
            return
        if self.options.dry_run:
            self._plan(pair)
            return
        extraction = fetch(pair, self.client, history, self.clock())
        entry = persist(extraction, self.store, self.run_id, self.clock())
        self.record(entry, extraction.result)

    def _catalog_changed_at(self, pair: Pair) -> datetime | None:
        """``meetings`` se vuelve a pedir si ``sessions`` cambió después de extraerlo."""
        if pair.endpoint != "meetings":
            return None
        sessions = last_success(self.history.get(("sessions", pair.season, None), []))
        return parse_timestamp(sessions.extracted_at) if sessions else None

    def _plan(self, pair: Pair) -> None:
        self.counts["planificados"] += 1
        emit(
            {
                "event": "plan",
                "endpoint": pair.endpoint,
                "season": pair.season,
                "session_key": pair.session_key,
                "api_url": pair.url,
                "writes": pair.landing_path(self.run_id),
            }
        )

    def execute(self) -> int:
        self.store.check()  # antes de llamar a la API (SPEC-001 §5, token vencido)
        self.load_manifest()
        try:
            catalogs = {s: self.discover(s) for s in dict.fromkeys(self.options.seasons)}
            chosen = self.choose_races({s: r for s, r in catalogs.items() if r is not None})
            for season, races in chosen.items():
                for pair in pairs_for(season, races, self.options.endpoints):
                    self.process(pair)
        finally:
            self.save_manifest()
        self._summary()
        return 1 if self.counts[Outcome.FAILED] else 0

    def outputs(self) -> dict[str, int]:
        """Lo que el workflow necesita para decidir si dispara el job. Los catálogos (`meetings`,
        `sessions`) no cuentan: sin una sesión nueva no hay nada para el job (SPEC-002 §3)."""
        session_files = sum(
            1
            for entry in self.written
            if entry.status == Outcome.SUCCEEDED
            and entry.path is not None
            and entry.session_key is not None
        )
        return {
            "session_files": session_files,
            "failed": self.counts[Outcome.FAILED],
            "failed_deadline": self.counts[DEADLINE_KEY],
        }

    def _summary(self) -> None:
        emit(
            {
                "event": "summary",
                "run_id": self.run_id,
                "dry_run": self.options.dry_run,
                "api_requests": self.client.request_count,
                "manifest": MANIFEST_PATH,
                **{k: v for k, v in sorted(self.counts.items())},
            }
        )


def write_outputs(path: str | None, outputs: dict[str, int]) -> None:
    """Agrega ``clave=valor`` al archivo de salidas del paso de Actions, si hay uno."""
    if not path:
        return
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.writelines(f"{key}={value}\n" for key, value in outputs.items())


def make_run_id(env: dict[str, str], now: datetime) -> str:
    """Identificador de corrida: el de GitHub Actions o, en local, la hora UTC."""
    if env.get("GITHUB_RUN_ID"):
        return f"{env['GITHUB_RUN_ID']}-{env.get('GITHUB_RUN_ATTEMPT', '1')}"
    return f"local-{now:%Y%m%dT%H%M%SZ}"


def parse_args(
    argv: Sequence[str] | None = None, now: Callable[[], datetime] = lambda: datetime.now(UTC)
) -> Options:
    parser = argparse.ArgumentParser(prog="python -m ingestion.run", description=__doc__)
    seasons = parser.add_mutually_exclusive_group(required=True)
    seasons.add_argument("--seasons", type=int, nargs="+", metavar="AÑO")
    seasons.add_argument(
        "--current-seasons",
        action="store_true",
        help="el año en curso y, en enero, también el anterior (corridas programadas)",
    )
    parser.add_argument("--session-keys", type=int, nargs="+", default=(), metavar="N")
    parser.add_argument(
        "--endpoints", nargs="+", choices=ENDPOINT_CHOICES, default=ENDPOINT_CHOICES
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="planifica: no pide datos ni escribe"
    )
    parser.add_argument("--force", action="store_true", help="vuelve a extraer aunque esté hecho")
    args = parser.parse_args(argv)
    return Options(
        seasons=current_seasons(now()) if args.current_seasons else tuple(args.seasons),
        endpoints=tuple(args.endpoints),
        session_keys=tuple(args.session_keys),
        dry_run=args.dry_run,
        force=args.force,
    )


def main(
    argv: Sequence[str] | None = None,
    client: OpenF1Client | None = None,
    store: Store | None = None,
    env: dict[str, str] | None = None,
) -> int:
    options = parse_args(argv)
    env = dict(os.environ) if env is None else env
    try:
        # Primero el contacto: sin User-Agent identificable no se hace ninguna solicitud (RNF-05).
        client = client or OpenF1Client(contact=env.get("PITWALL_CONTACT", ""))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    try:
        store = store or DatabricksVolume()
        run_id = make_run_id(env, datetime.now(UTC))
        run = Run(options, client, store, run_id)
        code = run.execute()
        write_outputs(env.get("GITHUB_OUTPUT"), run.outputs())
        return code
    except (UsageError, StoreError, ManifestError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    # En Windows, stdout y stderr no son UTF-8 cuando van a una tubería: los acentos del log y
    # de los mensajes saldrían rotos.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main())
