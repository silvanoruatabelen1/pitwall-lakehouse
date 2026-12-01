"""Funciones puras de perfilado: reciben registros y devuelven resultados, sin E/S."""

from __future__ import annotations

import gzip
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime
from itertools import pairwise
from typing import Any

Record = dict[str, Any]

NO_RESULTS = {"detail": "No results found."}


def parse_records(status: int, body: bytes) -> list[Record]:
    """Registros de una respuesta. El 404 de "sin resultados" es una lista vacía."""
    data = json.loads(body)
    if status == 200 and isinstance(data, list):
        return data
    if status == 404 and data == NO_RESULTS:
        return []
    raise ValueError(f"Respuesta inesperada: HTTP {status} {str(data)[:200]}")


def field_profile(records: list[Record]) -> dict[str, dict[str, Any]]:
    """Por campo: nulos (incluye ausentes), porcentaje y tipos JSON observados."""
    fields = sorted({name for record in records for name in record})
    profile = {}
    for name in fields:
        values = [record.get(name) for record in records]
        nulls = sum(value is None for value in values)
        profile[name] = {
            "nulls": nulls,
            "null_pct": round(100 * nulls / len(values), 2),
            "types": sorted({type(v).__name__ for v in values if v is not None}),
        }
    return profile


def compare_fields(observed: set[str], documented: set[str]) -> tuple[list[str], list[str]]:
    """(presentes no documentados, documentados ausentes)."""
    return sorted(observed - documented), sorted(documented - observed)


def type_matches(expected: str, observed: list[str]) -> bool:
    """¿Los tipos JSON observados caben en el tipo lógico de la SPEC?"""
    allowed = {
        "int": {"int"},
        "double": {"float", "int"},
        "string": {"str"},
        "boolean": {"bool"},
    }[expected]
    return bool(observed) and set(observed) <= allowed


def distinct_values(records: list[Record], field: str) -> Counter:
    return Counter(record.get(field) for record in records)


def count_duplicates(records: list[Record], key: tuple[str, ...]) -> int:
    """Registros que sobran respecto de una clave única."""
    counts = Counter(tuple(record.get(f) for f in key) for record in records)
    return sum(n - 1 for n in counts.values() if n > 1)


def count_null_keys(records: list[Record], key: tuple[str, ...]) -> int:
    return sum(any(record.get(f) is None for f in key) for record in records)


def percentile(values: list[float], q: float) -> float:
    """Percentil ``q`` (0 a 1) con interpolación lineal."""
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def duration_stats(laps: list[Record]) -> dict[str, Any]:
    values = [lap["lap_duration"] for lap in laps if lap.get("lap_duration") is not None]
    if not values:
        return {"n": 0}
    return {
        "n": len(values),
        "min": min(values),
        "p50": round(percentile(values, 0.5), 3),
        "p95": round(percentile(values, 0.95), 3),
        "max": max(values),
        "out_of_range": sum(not 60 <= v <= 200 for v in values),
    }


def lap_gaps(laps: list[Record]) -> dict[tuple[int, int], list[int]]:
    """Vueltas faltantes entre 1 y la máxima, por (sesión, piloto)."""
    seen: dict[tuple[int, int], set[int]] = defaultdict(set)
    for lap in laps:
        seen[(lap["session_key"], lap["driver_number"])].add(lap["lap_number"])
    gaps = {k: sorted(set(range(1, max(v) + 1)) - v) for k, v in seen.items()}
    return {k: v for k, v in gaps.items() if v}


def stint_overlaps(stints: list[Record]) -> list[tuple[Record, Record]]:
    """DQ-05: pares consecutivos de un piloto cuyos rangos de vueltas se pisan."""
    by_driver: dict[tuple[int, int], list[Record]] = defaultdict(list)
    for stint in stints:
        if stint.get("lap_start") is not None and stint.get("lap_end") is not None:
            by_driver[(stint["session_key"], stint["driver_number"])].append(stint)
    overlaps = []
    for rows in by_driver.values():
        rows.sort(key=lambda s: s["stint_number"])
        overlaps += [(a, b) for a, b in pairwise(rows) if b["lap_start"] <= a["lap_end"]]
    return overlaps


def orphan_laps(laps: list[Record], drivers: list[Record]) -> int:
    """DQ-06: vueltas cuyo (sesión, piloto) no está en ``drivers``."""
    known = {(d["session_key"], d["driver_number"]) for d in drivers}
    return sum((lap["session_key"], lap["driver_number"]) not in known for lap in laps)


def pit_alignment(pits: list[Record], laps: list[Record]) -> Counter:
    """Dónde está ``is_pit_out_lap`` respecto de ``pit.lap_number`` (L)."""
    by_lap = {(r["session_key"], r["driver_number"], r["lap_number"]): r for r in laps}
    result: Counter = Counter()
    for pit in pits:
        base = (pit["session_key"], pit["driver_number"])
        number = pit.get("lap_number")
        if number is None:
            result["pit sin lap_number"] += 1
            continue
        following = by_lap.get((*base, number + 1))
        if following and following.get("is_pit_out_lap"):
            result["salida en L+1"] += 1
        elif by_lap.get((*base, number), {}).get("is_pit_out_lap"):
            result["salida en L"] += 1
        elif following is None:
            result["no existe la vuelta L+1"] += 1
        else:
            result["L+1 existe y no está marcada"] += 1
    return result


def pit_out_without_pit(pits: list[Record], laps: list[Record]) -> int:
    """Vueltas de salida sin un registro en ``pit`` en la vuelta anterior."""
    stops = {(p["session_key"], p["driver_number"], p.get("lap_number")) for p in pits}
    return sum(
        bool(r.get("is_pit_out_lap"))
        and (r["session_key"], r["driver_number"], r["lap_number"] - 1) not in stops
        for r in laps
    )


def compare_pit_fields(pits: list[Record]) -> dict[str, Any]:
    both = [
        p for p in pits if p.get("pit_duration") is not None and p.get("lane_duration") is not None
    ]
    stops = [p["stop_duration"] for p in pits if p.get("stop_duration") is not None]
    lane = [p["lane_duration"] for p in pits if p.get("lane_duration") is not None]
    return {
        "rows": len(pits),
        "comparable": len(both),
        "equal": sum(p["pit_duration"] == p["lane_duration"] for p in both),
        "pit_duration_nulls": sum(p.get("pit_duration") is None for p in pits),
        "lane_duration_nulls": len(pits) - len(lane),
        "stop_duration_nulls": len(pits) - len(stops),
        "stop_above_lane": sum(
            p.get("stop_duration") is not None
            and p.get("lane_duration") is not None
            and p["stop_duration"] > p["lane_duration"]
            for p in pits
        ),
        "lane_min": min(lane, default=None),
        "lane_max": max(lane, default=None),
        "lane_over_60": sum(v > 60 for v in lane),
    }


def race_flags(race_control: list[Record], weather: list[Record]) -> dict[str, bool]:
    """Condiciones de una sesión usadas para estratificar la muestra."""
    safety = [
        (m.get("message") or "").upper() for m in race_control if m.get("category") == "SafetyCar"
    ]
    return {
        "red_flag": any(m.get("flag") == "RED" for m in race_control),
        "rain": any(w.get("rainfall") for w in weather),
        "vsc": any("VIRTUAL" in m or "VSC" in m for m in safety),
        "safety_car": any("VIRTUAL" not in m and "VSC" not in m for m in safety),
    }


def lap_count_check(
    laps: list[Record], stints: list[Record], results: list[Record]
) -> list[dict[str, Any]]:
    """Por (sesión, piloto): filas de ``laps`` frente a stints y resultado oficial."""
    numbers: dict[tuple[int, int], list[int]] = defaultdict(list)
    durations: dict[tuple[int, int, int], float | None] = {}
    for lap in laps:
        numbers[(lap["session_key"], lap["driver_number"])].append(lap["lap_number"])
        row_key = (lap["session_key"], lap["driver_number"], lap["lap_number"])
        durations[row_key] = lap.get("lap_duration")
    stint_end: dict[tuple[int, int], int] = {}
    for s in stints:
        if s.get("lap_end") is not None:
            key = (s["session_key"], s["driver_number"])
            stint_end[key] = max(stint_end.get(key, 0), s["lap_end"])
    official = {(r["session_key"], r["driver_number"]): r.get("number_of_laps") for r in results}
    rows = []
    for key in sorted(set(numbers) | set(official)):
        found = numbers.get(key, [])
        rows.append(
            {
                "session_key": key[0],
                "driver_number": key[1],
                "rows": len(found),
                "max_lap": max(found, default=0),
                "stint_end": stint_end.get(key),
                "official": official.get(key),
                "missing": sorted(set(range(1, max(found, default=0) + 1)) - set(found)),
                "last_duration": durations.get((*key, max(found, default=0))),
            }
        )
    return rows


def raw_sha256(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def canonical_sha256(records: list[Record], key: tuple[str, ...]) -> str:
    """Hash independiente del orden de las filas y de las claves JSON."""

    def sort_key(record: Record) -> tuple[str, str]:
        full = json.dumps(record, sort_keys=True, ensure_ascii=False)
        return json.dumps([record.get(f) for f in key]), full

    ordered = sorted(records, key=sort_key)
    text = json.dumps(ordered, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return raw_sha256(text.encode("utf-8"))


def sizes(records: list[Record], body: bytes) -> dict[str, int]:
    """Bytes del cuerpo, del cuerpo en gzip y del JSON Lines en gzip (formato raw)."""
    lines = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    return {
        "raw": len(body),
        "raw_gzip": len(gzip.compress(body, mtime=0)),
        "jsonl_gzip": len(gzip.compress(lines.encode("utf-8"), mtime=0)),
    }


def backfill_estimate(races: int, seasons: int, per_race: int, interval_s: float) -> dict:
    """Solicitudes (por carrera más ``meetings`` y ``sessions`` por temporada) y duración."""
    requests_needed = races * per_race + seasons * 2
    return {"requests": requests_needed, "minutes": round(requests_needed * interval_s / 60, 1)}


def trim_fixture(records: list[Record], limit: int = 50, first: str | None = None) -> list[Record]:
    """Hasta ``limit`` filas; si se indica ``first``, prioriza las de esa categoría."""
    if first is None:
        return records[:limit]
    priority = [r for r in records if r.get("category") == first]
    rest = [r for r in records if r.get("category") != first]
    return (priority + rest)[:limit]


def request_summary(entries: list[Record], window_s: int = 60) -> dict[str, Any]:
    """Resumen del registro de intentos: estados, reintentos y pico por ventana."""
    times = [datetime.fromisoformat(e["fetched_at"]) for e in entries]
    peak = max(
        (sum(0 <= (b - a).total_seconds() < window_s for b in times) for a in times), default=0
    )
    return {
        "attempts": len(entries),
        "statuses": dict(Counter(e["status"] for e in entries)),
        "retries": sum(e["attempt"] > 1 for e in entries),
        "peak_per_window": peak,
    }


def compare_snapshots(previous: dict[str, Any], current: dict[str, Any]) -> dict[str, dict]:
    """Cambios por endpoint entre dos manifiestos de snapshot de la misma sesión."""
    if previous["session_key"] != current["session_key"]:
        raise ValueError("Los snapshots son de sesiones distintas")
    result = {}
    for endpoint, now in current["endpoints"].items():
        before = previous["endpoints"].get(endpoint)
        result[endpoint] = {
            "raw_equal": bool(before) and before["raw_sha256"] == now["raw_sha256"],
            "content_equal": bool(before) and before["canonical_sha256"] == now["canonical_sha256"],
            "rows_before": before["rows"] if before else None,
            "rows_now": now["rows"],
        }
    return result
