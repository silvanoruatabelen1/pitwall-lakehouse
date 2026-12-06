"""Snapshot de la carrera terminada más reciente y comparación con el anterior (T7).

Uso: ``python -m exploration.snapshot_latest_race [--session-key N]``.
Los cuerpos crudos quedan en la caché (fuera de Git); en ``evidence/s1/`` sólo van hashes.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from exploration import profiling as pf
from exploration.openf1_client import OpenF1Client
from exploration.run_s1 import finished_races, table
from exploration.spec import NATURAL_KEYS, SESSION_ENDPOINTS

OUT = Path("evidence/s1")


def previous_manifest(directory: Path, session_key: int) -> dict | None:
    """El manifiesto más reciente de esa sesión (el nombre lleva la fecha y ordena)."""
    found = sorted(directory.glob(f"t7_snapshot_{session_key}_*.json"))
    return json.loads(found[-1].read_text(encoding="utf-8")) if found else None


def take_snapshot(client: OpenF1Client, session_key: int | None, now: datetime) -> dict:
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    # La variante por fecha obliga a descargar de nuevo: es el objetivo del snapshot.
    if session_key is None:
        response = client.get(f"sessions?year={now.year}", variant=stamp)
        races = finished_races(pf.parse_records(response.status, response.body), now)
        if not races:
            raise SystemExit(f"No hay carreras terminadas en {now.year}: usá --session-key")
        session_key = races[-1]["session_key"]
    endpoints = {}
    for endpoint in SESSION_ENDPOINTS:
        response = client.get(f"{endpoint}?session_key={session_key}", variant=stamp)
        records = pf.parse_records(response.status, response.body)
        endpoints[endpoint] = {
            "status": response.status,
            "rows": len(records),
            "bytes": len(response.body),
            "raw_sha256": pf.raw_sha256(response.body),
            "canonical_sha256": pf.canonical_sha256(records, NATURAL_KEYS[endpoint]),
            "fetched_at": response.fetched_at,
        }
    return {"session_key": session_key, "taken_at": stamp, "endpoints": endpoints}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--session-key", type=int, help="fija la sesión a comparar")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    current = take_snapshot(OpenF1Client(), args.session_key, datetime.now(UTC))
    key = current["session_key"]
    previous = previous_manifest(OUT, key)
    path = OUT / f"t7_snapshot_{key}_{current['taken_at']}.json"
    path.write_text(json.dumps(current, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"Snapshot de session_key={key} guardado en {path}")
    if previous is None:
        print("No hay un snapshot anterior de esta sesión: es el de referencia (T0).")
        return
    changes = pf.compare_snapshots(previous, current)
    rows = [
        [
            name,
            c["rows_before"],
            c["rows_now"],
            "sí" if c["raw_equal"] else "no",
            "sí" if c["content_equal"] else "no",
        ]
        for name, c in changes.items()
    ]
    report = (
        f"# T7. Comparación de snapshots (`session_key={key}`)\n\n"
        f"Anterior: {previous['taken_at']}. Actual: {current['taken_at']}.\n\n"
        + table(["Endpoint", "Filas antes", "Filas ahora", "Crudo igual", "Contenido igual"], rows)
        + "\n"
    )
    out = OUT / f"t7_comparacion_{key}_{current['taken_at']}.md"
    out.write_text(report, encoding="utf-8", newline="\n")
    print(report)


if __name__ == "__main__":
    main()
