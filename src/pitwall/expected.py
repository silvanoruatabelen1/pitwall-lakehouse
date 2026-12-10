"""Qué debería haber en Bronze según el manifiesto de ingesta (SPEC-001 §3). Funciones puras."""

from __future__ import annotations

import json
from collections import Counter

# Una línea vigente por par: lo que Silver tomará como última extracción.
BY_KEY = ("endpoint", "season", "session_key")
# Una línea vigente por archivo: lo que contiene Bronze, que sólo agrega. Difiere de BY_KEY
# cuando un par se extrajo más de una vez, porque cada extracción deja su propio archivo.
BY_PATH = ("path",)


def latest_succeeded(manifest: str, group_by: tuple[str, ...]) -> list[dict]:
    """Última línea ``SUCCEEDED`` de cada grupo, en el orden del manifiesto.

    Un 200 con lista vacía es ``SUCCEEDED`` sin archivo: cuenta como última extracción de su clave,
    y se descarta sólo al agrupar por archivo.
    """
    latest: dict[tuple, dict] = {}
    for line in manifest.splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        if entry["status"] != "SUCCEEDED" or ("path" in group_by and entry["path"] is None):
            continue
        latest[tuple(entry[name] for name in group_by)] = entry
    return list(latest.values())


def expected_rows(manifest: str, group_by: tuple[str, ...] = BY_PATH) -> dict[str, int]:
    """Filas por endpoint según el ``record_count`` de las líneas vigentes."""
    rows: Counter[str] = Counter()
    for entry in latest_succeeded(manifest, group_by):
        rows[entry["endpoint"]] += entry["record_count"]
    return dict(rows)


def expected_files(manifest: str) -> set[str]:
    return {entry["path"] for entry in latest_succeeded(manifest, BY_PATH)}
