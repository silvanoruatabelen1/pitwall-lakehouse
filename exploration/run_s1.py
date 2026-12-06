"""Ejecuta T1 a T6 del Sprint 1 y escribe los resultados en ``evidence/s1/``.

Uso: ``python -m exploration.run_s1`` con ``PITWALL_CONTACT`` definida. Reejecutar lee
la caché de ``.cache/openf1/`` y no vuelve a llamar a la API.
"""

from __future__ import annotations

import json
import platform
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from exploration import profiling as pf
from exploration.openf1_client import MIN_INTERVAL_S, OpenF1Client, Response
from exploration.spec import (
    DOCUMENTED_FIELDS,
    ENDPOINTS,
    NATURAL_KEYS,
    SESSION_ENDPOINTS,
    SPEC_TYPES,
)

OUT = Path("evidence/s1")
FIXTURES = Path("tests/fixtures/openf1")
CONTRACT = Path("docs/data_contract.md")
SEASONS = (2023, 2024, 2025, 2026)
BASELINE = 9472
SHANGHAI_PAIR = (9672, 9673)
# Candidatas por (año, país); las condiciones se verifican con los datos descargados.
CANDIDATES = (
    (2023, "Australia"),
    (2023, "Netherlands"),
    (2024, "Brazil"),
    (2025, "Australia"),
    (2025, "United Kingdom"),
)
# Fecha de corte fija: sin ella, reejecutar más tarde cambiaría la muestra y la evidencia.
AS_OF = datetime(2026, 12, 1, 12, 57, tzinfo=UTC)
ATTRIBUTION = "Datos: [OpenF1](https://openf1.org/), licencia CC BY-NC-SA 4.0."


@dataclass
class Fetch:
    endpoint: str
    scope: str
    response: Response
    records: list[pf.Record]


def table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = [headers, ["---"] * len(headers), *rows]
    return "\n".join(
        "| " + " | ".join("—" if c is None else str(c).replace("|", "/") for c in row) + " |"
        for row in lines
    )


def write(name: str, title: str, parts: list[str]) -> None:
    header = [f"# {title}", f"Generado por `python -m exploration.run_s1`. {ATTRIBUTION}"]
    (OUT / name).write_text("\n\n".join(header + parts) + "\n", encoding="utf-8", newline="\n")


def fetch(client: OpenF1Client, endpoint: str, filters: str, variant: str = "") -> Fetch:
    response = client.get(f"{endpoint}?{filters}", variant)
    records = pf.parse_records(response.status, response.body)
    return Fetch(endpoint, filters, response, records)


# --- T1 y T2 -----------------------------------------------------------------------


def t1_discovery(seasons: dict[int, dict[str, Fetch]], now: datetime) -> None:
    rows = []
    for year, data in seasons.items():
        counts = Counter(
            (s.get("session_name"), s.get("session_type"), s.get("is_cancelled"))
            for s in data["sessions"].records
        )
        rows += [[year, *key, n] for key, n in sorted(counts.items(), key=str)]
    finished = [
        [year, len(finished_races(data["sessions"].records, now)), len(data["meetings"].records)]
        for year, data in seasons.items()
    ]
    races = [
        s
        for s in seasons[max(SEASONS)]["sessions"].records
        if s["session_name"] == "Race" and not s["is_cancelled"]
    ]
    races.sort(key=lambda s: s["date_start"])
    done = [s for s in races if datetime.fromisoformat(s["date_end"]) < now]
    nearby = done[-1:] + races[len(done) : len(done) + 1]
    nearby_rows = [
        [s["session_key"], s["circuit_short_name"], s["date_start"], s["date_end"]] for s in nearby
    ]
    write(
        "t1_sesiones.md",
        "T1. Sesiones por temporada",
        [
            table(["Año", "session_name", "session_type", "is_cancelled", "Sesiones"], rows),
            "## Carreras terminadas y no canceladas (`session_name = Race`)",
            f"Corte: {AS_OF:%d/%m/%Y %H:%M} UTC.",
            table(["Año", "Carreras", "Filas en `meetings`"], finished),
            "## Última carrera terminada y siguiente",
            table(["session_key", "Circuito", "date_start", "date_end"], nearby_rows),
        ],
    )


def finished_races(sessions: list[pf.Record], now: datetime) -> list[pf.Record]:
    return sorted(
        (
            s
            for s in sessions
            if s.get("session_name") == "Race"
            and not s.get("is_cancelled")
            and datetime.fromisoformat(s["date_end"]) < now
        ),
        key=lambda s: s["date_start"],
    )


def select_sample(sessions: list[pf.Record], now: datetime) -> dict[int, tuple[pf.Record, str]]:
    by_key = {s["session_key"]: s for s in sessions}
    sample = {BASELINE: (by_key[BASELINE], "línea base")}
    for key in SHANGHAI_PAIR:
        sample[key] = (by_key[key], "par sprint/carrera de Shanghai 2024")
    races = finished_races(sessions, now)
    for year, country in CANDIDATES:
        found = [s for s in races if s["year"] == year and s["country_name"] == country]
        if len(found) != 1:
            raise RuntimeError(f"Candidata {year} {country}: {len(found)} carreras")
        sample[found[0]["session_key"]] = (found[0], "candidata por condiciones")
    latest = [s for s in races if s["year"] == max(SEASONS)]
    if latest:
        sample[latest[0]["session_key"]] = (latest[0], "primera carrera 2026")
        sample[latest[-1]["session_key"]] = (latest[-1], "última carrera 2026")
    return sample


def t2_sample(sample: dict, data: dict[int, dict[str, Fetch]]) -> None:
    rows, totals = [], Counter()
    for key, (session, reason) in sample.items():
        flags = pf.race_flags(data[key]["race_control"].records, data[key]["weather"].records)
        if session["session_name"] == "Race":
            totals.update(name for name, value in flags.items() if value)
        marks = ["sí" if flags[f] else "no" for f in ("red_flag", "rain", "safety_car", "vsc")]
        rows.append(
            [key, session["year"], session["circuit_short_name"], session["session_name"]]
            + marks
            + [reason]
        )
    headers = ["session_key", "Año", "Circuito", "session_name", "Roja", "Lluvia", "SC", "VSC"]
    races = sum(s["session_name"] == "Race" for s, _ in sample.values())
    write(
        "t2_muestra.md",
        "T2. Muestra estratificada",
        [
            table([*headers, "Motivo"], rows),
            f"Sesiones: {len(rows)} ({races} con `session_name = Race`). Carreras con cada "
            f"condición: bandera roja {totals['red_flag']}, lluvia {totals['rain']}, auto de "
            f"seguridad {totals['safety_car']}, virtual {totals['vsc']}.",
            "La selección es intencional, no aleatoria: sirve para cubrir casos, no para "
            "estimar frecuencias.",
        ],
    )


# --- T3 ----------------------------------------------------------------------------


def t3_extraction(fetches: list[Fetch], log: Path) -> None:
    rows = [
        [
            f.endpoint,
            f"`{f.scope}`",
            f.response.status,
            len(f.records),
            len(f.response.body),
            f.response.elapsed_s,
            f.response.fetched_at,
        ]
        for f in fetches
    ]
    header_names = Counter(h.lower() for f in fetches for h in f.response.headers)
    limit_headers = sorted(
        h for h in header_names if "ratelimit" in h.replace("-", "") or h == "retry-after"
    )
    shown = ("content-type", "content-encoding", "cache-control", "cf-cache-status")
    header_rows = []
    for name, n in sorted(header_names.items()):
        values = set()
        if name in shown or name in limit_headers:
            for f in fetches:
                values |= {v for k, v in f.response.headers.items() if k.lower() == name}
        header_rows.append([f"`{name}`", n, ", ".join(sorted(values)[:5]) or None])
    statuses = Counter(f.response.status for f in fetches)
    entries = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    total = pf.request_summary(entries)
    times = [f.response.elapsed_s for f in fetches]
    write(
        "t3_extraccion.md",
        "T3. Extracción",
        [
            f"Respuestas: {len(fetches)}. Estados: {dict(statuses)}. Tiempo por solicitud: "
            f"mediana {pf.percentile(times, 0.5):.3f} s, máximo {max(times):.3f} s.",
            "Cabeceras de límite de tasa (`Retry-After`, `X-RateLimit-*`): "
            + (", ".join(limit_headers) if limit_headers else "ninguna en estas respuestas."),
            "## Registro acumulado de intentos",
            f"Incluye las consultas de prueba y los snapshots. Intentos: {total['attempts']}. "
            f"Estados: {total['statuses']}. Reintentos: {total['retries']}. Máximo en una "
            f"ventana de 60 s: {total['peak_per_window']} (límite citado: 30; fuente a confirmar).",
            "## Cabeceras observadas",
            "Sólo se muestran valores de las cabeceras de contenido, caché y límite.",
            table(["Cabecera", "Respuestas", "Valores"], header_rows),
            "## Solicitudes",
            table(
                ["Endpoint", "Filtro", "HTTP", "Filas", "Bytes", "Segundos", "Fecha (UTC)"],
                rows,
            ),
        ],
    )


# --- T4 ----------------------------------------------------------------------------


def field_table(endpoint: str, records: list[pf.Record]) -> str:
    rows = []
    for name, info in pf.field_profile(records).items():
        expected = SPEC_TYPES[endpoint].get(name)
        match = None
        if expected:
            match = "sí" if pf.type_matches(expected, info["types"]) else "**no**"
        rows.append(
            [
                f"`{name}`",
                ", ".join(info["types"]) or "sólo nulos",
                info["null_pct"],
                expected,
                match,
            ]
        )
    return table(["Campo", "Tipos JSON", "% nulos", "Tipo SPEC-003", "Coincide"], rows)


def t4_profile(sample: dict, data: dict, merged: dict[str, list[pf.Record]], seasons: dict) -> None:
    summary, fields = [], []
    for endpoint in ENDPOINTS:
        records = merged[endpoint]
        observed = set(pf.field_profile(records))
        extra, missing = pf.compare_fields(observed, DOCUMENTED_FIELDS[endpoint])
        spec_missing = sorted(set(SPEC_TYPES[endpoint]) - observed)
        key = NATURAL_KEYS[endpoint]
        summary.append(
            [
                endpoint,
                len(records),
                ", ".join(key),
                pf.count_null_keys(records, key),
                pf.count_duplicates(records, key),
                ", ".join(extra) or None,
                ", ".join(missing) or None,
                ", ".join(spec_missing) or None,
            ]
        )
        fields += [f"### {endpoint}", field_table(endpoint, records)]
    categorical = [
        [
            endpoint,
            field,
            ", ".join(
                f"{v} ({n})"
                for v, n in sorted(
                    pf.distinct_values(merged[endpoint], field).items(), key=lambda x: -x[1]
                )
            ),
        ]
        for endpoint, field in (
            ("stints", "compound"),
            ("race_control", "category"),
            ("race_control", "flag"),
            ("race_control", "scope"),
            ("weather", "rainfall"),
        )
    ]
    per_session, durations, overlap_rows = [], [], []
    for key, (session, _) in sample.items():
        d = {name: data[key][name].records for name in SESSION_ENDPOINTS}
        gaps = pf.lap_gaps(d["laps"])
        overlaps = pf.stint_overlaps(d["stints"])
        label = f"{session['year']} {session['circuit_short_name']} {session['session_name']}"
        per_session.append(
            [
                key,
                label,
                len(gaps),
                sum(map(len, gaps.values())),
                len(overlaps),
                pf.orphan_laps(d["laps"], d["drivers"]),
                pf.count_duplicates(d["race_control"], ("session_key", "date")),
            ]
        )
        s = pf.duration_stats(d["laps"])
        nulls = len(d["laps"]) - s["n"]
        durations.append(
            [
                label,
                s["n"],
                nulls,
                s.get("min"),
                s.get("p50"),
                s.get("p95"),
                s.get("max"),
                s.get("out_of_range"),
            ]
        )
        overlap_rows += [
            [
                key,
                a["driver_number"],
                f"{a['lap_start']}–{a['lap_end']}",
                f"{b['lap_start']}–{b['lap_end']}",
            ]
            for a, b in overlaps
        ]
    season_rows = [
        [year, name, len(f.records), pf.count_duplicates(f.records, NATURAL_KEYS[name])]
        for year, d in seasons.items()
        for name, f in d.items()
    ]
    parts = [
        "`meetings` y `sessions` se perfilan sobre las temporadas completas; el resto, sobre "
        "las sesiones de la muestra.",
        table(
            [
                "Endpoint",
                "Filas",
                "Clave candidata",
                "Claves nulas",
                "Duplicados",
                "No documentados",
                "Documentados ausentes",
                "De SPEC-003 ausentes",
            ],
            summary,
        ),
        "## Duplicados por temporada",
        table(["Año", "Endpoint", "Filas", "Duplicados"], season_rows),
        "## Valores categóricos",
        table(["Endpoint", "Campo", "Valores (filas)"], categorical),
        "## Controles por sesión",
        table(
            [
                "session_key",
                "Sesión",
                "Pilotos con huecos",
                "Vueltas faltantes",
                "Solapamientos (DQ-05)",
                "Vueltas huérfanas (DQ-06)",
                "Repetidos en race_control por (sesión, fecha)",
            ],
            per_session,
        ),
        "## Solapamientos de stints",
        table(["session_key", "Piloto", "Stint anterior", "Stint siguiente"], overlap_rows)
        if overlap_rows
        else "No se encontraron.",
        "## `lap_duration` por sesión (segundos)",
        table(
            ["Sesión", "Con valor", "Nulos", "Mín.", "p50", "p95", "Máx.", "Fuera de 60–200"],
            durations,
        ),
        "## Campos",
        *fields,
    ]
    write("t4_perfil.md", "T4. Perfil por endpoint", parts)


# --- T5 ----------------------------------------------------------------------------


def t5_tests(client: OpenF1Client, sample: dict, data: dict) -> list[Fetch]:
    parts, extra = [], []
    meeting = sample[BASELINE][0]["meeting_key"]
    rows = []
    for filters in (f"session_key={BASELINE}", f"meeting_key={meeting}"):
        response = client.get(f"meetings?{filters}")
        body = json.loads(response.body)
        result = f"{len(body)} filas" if isinstance(body, list) else json.dumps(body)
        rows.append([f"`meetings?{filters}`", response.status, result])
    parts += ["## a) Filtro de `meetings`", table(["Consulta", "HTTP", "Resultado"], rows)]

    pit_rows, align_rows = [], []
    for key, (session, _) in sample.items():
        pits, laps = data[key]["pit"].records, data[key]["laps"].records
        c = pf.compare_pit_fields(pits)
        pit_rows.append(
            [
                key,
                session["year"],
                c["rows"],
                f"{c['equal']}/{c['comparable']}",
                c["pit_duration_nulls"],
                c["lane_duration_nulls"],
                c["stop_duration_nulls"],
                c["stop_above_lane"],
                c["lane_min"],
                c["lane_max"],
                c["lane_over_60"],
            ]
        )
        align = pf.pit_alignment(pits, laps)
        align_rows.append(
            [
                key,
                len(pits),
                align["salida en L+1"],
                align["salida en L"],
                align["no existe la vuelta L+1"],
                align["L+1 existe y no está marcada"],
                align["pit sin lap_number"],
                pf.pit_out_without_pit(pits, laps),
            ]
        )
    parts += [
        "## b) Campos de `pit`",
        table(
            [
                "session_key",
                "Año",
                "Filas",
                "pit = lane",
                "Nulos pit",
                "Nulos lane",
                "Nulos stop",
                "stop > lane",
                "lane mín.",
                "lane máx.",
                "lane > 60 s",
            ],
            pit_rows,
        ),
        "Relación con `is_pit_out_lap` (L = `pit.lap_number`):",
        table(
            [
                "session_key",
                "Paradas",
                "Salida en L+1",
                "Salida en L",
                "Sin vuelta L+1",
                "L+1 sin marca",
                "Sin lap_number",
                "Salidas sin pit en L-1",
            ],
            align_rows,
        ),
    ]

    messages: Counter = Counter()
    other: Counter = Counter()
    null_rows = []
    for key in sample:
        control = data[key]["race_control"].records
        safety = [m for m in control if m.get("category") == "SafetyCar"]
        messages.update((m.get("flag"), m.get("message")) for m in safety)
        other.update(
            (m.get("category"), m.get("message"))
            for m in control
            if m.get("category") != "SafetyCar"
            and any(t in (m.get("message") or "") for t in ("SAFETY CAR", "VSC"))
        )
        null_rows.append(
            [
                key,
                len(control),
                sum(m.get("lap_number") is None for m in control),
                len(safety),
                sum(m.get("lap_number") is None for m in safety),
                sum(m.get("flag") == "RED" for m in control),
            ]
        )
    parts += [
        "## c) Auto de seguridad y virtual en `race_control`",
        table(
            ["flag", "message (category = SafetyCar)", "Veces"],
            [[f, m, n] for (f, m), n in sorted(messages.items(), key=str)],
        ),
        "Mensajes de otras categorías que mencionan auto de seguridad o VSC:",
        table(
            ["category", "message", "Veces"],
            [[c, m, n] for (c, m), n in sorted(other.items(), key=str)],
        )
        if other
        else "Ninguno.",
        table(
            [
                "session_key",
                "Mensajes",
                "lap_number nulo",
                "SafetyCar",
                "SafetyCar sin lap_number",
                "flag = RED",
            ],
            null_rows,
        ),
    ]

    sequence = [
        [key, m["date"], m["lap_number"], m["category"], m["message"]]
        for key in sample
        if key == SHANGHAI_PAIR[1]
        or any(x.get("flag") == "RED" for x in data[key]["race_control"].records)
        for m in data[key]["race_control"].records
        if is_neutralization_message(m)
    ]
    parts += [
        "### Secuencia en las sesiones con bandera roja y en Shanghai",
        table(["session_key", "Fecha", "Vuelta", "category", "message"], sequence),
    ]

    count_rows, mismatch_rows = [], []
    for key in sample:
        result = fetch(client, "session_result", f"session_key={key}")
        extra.append(result)
        checks = pf.lap_count_check(
            data[key]["laps"].records, data[key]["stints"].records, result.records
        )
        known = [c for c in checks if c["official"] is not None]
        differs = [c for c in known if c["rows"] != c["official"]]
        count_rows.append(
            [
                key,
                len(data[key]["laps"].records),
                sum(c["official"] for c in known),
                len(known),
                len(checks) - len(known),
                len(differs),
                sum(c["stint_end"] is not None and c["stint_end"] != c["max_lap"] for c in checks),
            ]
        )
        mismatch_rows += [
            [
                key,
                c["driver_number"],
                c["rows"],
                c["max_lap"],
                c["stint_end"],
                c["official"],
                ", ".join(map(str, c["missing"])) or None,
                c["last_duration"],
            ]
            for c in differs
        ]
    parts += [
        "## d) Paginación o truncamiento",
        "Referencia: `session_result.number_of_laps` (consulta adicional a los seis endpoints) "
        "y `stints.lap_end`.",
        table(
            [
                "session_key",
                "Filas en laps",
                "Suma oficial",
                "Pilotos con dato oficial",
                "Sin dato oficial",
                "Pilotos con diferencia",
                "stint_end ≠ vuelta máx.",
            ],
            count_rows,
        ),
        table(
            [
                "session_key",
                "Piloto",
                "Filas",
                "Vuelta máx.",
                "stint_end",
                "Oficial",
                "Vueltas faltantes",
                "lap_duration de la última fila",
            ],
            mismatch_rows,
        )
        if mismatch_rows
        else "Sin diferencias con el dato oficial.",
    ]

    repro = []
    for endpoint in SESSION_ENDPOINTS:
        first = data[BASELINE][endpoint]
        second = fetch(client, endpoint, f"session_key={BASELINE}", variant="repro")
        extra.append(second)
        key = NATURAL_KEYS[endpoint]
        a, b = first.response.body, second.response.body
        repro.append(
            [
                endpoint,
                first.response.fetched_at,
                second.response.fetched_at,
                pf.raw_sha256(a)[:16],
                pf.raw_sha256(b)[:16],
                "sí" if a == b else "no",
                "sí"
                if pf.canonical_sha256(first.records, key)
                == pf.canonical_sha256(second.records, key)
                else "no",
            ]
        )
    parts += [
        f"## e) Reproducibilidad (`session_key={BASELINE}`)",
        table(
            [
                "Endpoint",
                "1ª descarga",
                "2ª descarga",
                "sha256 crudo 1",
                "sha256 crudo 2",
                "Crudo igual",
                "Contenido canónico igual",
            ],
            repro,
        ),
        "Mide estabilidad entre dos descargas cercanas en el tiempo; la estabilidad a 24 h se "
        "mide con el snapshot (T7).",
    ]
    write("t5_pruebas.md", "T5. Pruebas específicas", parts)
    return extra


def is_neutralization_message(message: pf.Record) -> bool:
    """Mensajes que abren, cierran o reanudan una neutralización."""
    text = message.get("message") or ""
    return (
        message.get("category") in ("SafetyCar", "SessionStatus")
        or message.get("flag") in ("RED", "CHEQUERED")
        or "ROLLING START" in text
    )


# --- T6 ----------------------------------------------------------------------------


def t6_volume(sample: dict, data: dict, seasons: dict) -> None:
    race_keys = [k for k, (s, _) in sample.items() if s["session_name"] == "Race"]
    count = {y: len(finished_races(d["sessions"].records, AS_OF)) for y, d in seasons.items()}
    rows, mean_total = [], Counter()
    for endpoint in SESSION_ENDPOINTS:
        values = [
            pf.sizes(data[k][endpoint].records, data[k][endpoint].response.body) for k in race_keys
        ]
        mean = {m: sum(v[m] for v in values) / len(values) for m in values[0]}
        mean_total.update(mean)
        rows.append(
            [
                endpoint,
                round(sum(len(data[k][endpoint].records) for k in race_keys) / len(race_keys)),
                round(mean["raw"]),
                round(mean["raw_gzip"]),
                round(mean["jsonl_gzip"]),
                max(v["raw"] for v in values),
            ]
        )
    season_sizes = Counter()
    for d in seasons.values():
        for f in d.values():
            season_sizes.update(pf.sizes(f.records, f.response.body))
    extrapolation, estimates = [], []
    for label, years in (("2023–2025", (2023, 2024, 2025)), ("2023–2026", SEASONS)):
        races = sum(count[y] for y in years)
        extrapolation.append(
            [label, races]
            + [round(mean_total[m] * races / 1e6, 2) for m in ("raw", "raw_gzip", "jsonl_gzip")]
        )
        for per_race, note in ((6, "6 endpoints"), (8, "8, repitiendo meetings y sessions")):
            # Con 8 por carrera, meetings y sessions ya están contados en cada sesión.
            seasons_extra = len(years) if per_race == 6 else 0
            e = pf.backfill_estimate(races, seasons_extra, per_race, MIN_INTERVAL_S)
            estimates.append([label, note, e["requests"], e["minutes"]])
    write(
        "t6_volumetria.md",
        "T6. Volumetría",
        [
            f"Promedio por carrera sobre {len(race_keys)} carreras de la muestra (sin sprint). "
            "Es una muestra intencional: la extrapolación es una estimación. Los tamaños en gzip "
            f"se midieron con Python {platform.python_version()}: el compresor cambia entre "
            "versiones y el mismo contenido puede variar unos pocos por ciento.",
            table(
                [
                    "Endpoint",
                    "Filas",
                    "Bytes crudos",
                    "Bytes crudos gzip",
                    "Bytes JSONL gzip",
                    "Máx. crudos",
                ],
                rows,
            ),
            "## Extrapolación (6 endpoints por sesión, en MB = 10⁶ bytes)",
            table(["Temporadas", "Carreras", "Crudo", "Crudo gzip", "JSONL gzip"], extrapolation),
            f"`meetings` y `sessions` de las cuatro temporadas suman {season_sizes['raw']} bytes "
            f"crudos y {season_sizes['jsonl_gzip']} en JSONL gzip.",
            f"## Backfill con una solicitud cada {MIN_INTERVAL_S} s",
            table(["Temporadas", "Solicitudes por carrera", "Total", "Minutos mínimos"], estimates),
            "Duración mínima calculada, no ejecutada. No incluye reintentos ni la subida al "
            "volumen.",
        ],
    )


# --- Fixtures y contrato -----------------------------------------------------------


def write_fixtures(data: dict, seasons: dict, rain_key: int, safety_key: int) -> None:
    base = data[BASELINE]
    content = {
        "meetings": pf.trim_fixture(seasons[2024]["meetings"].records),
        "sessions": pf.trim_fixture(seasons[2024]["sessions"].records),
        "drivers": pf.trim_fixture(base["drivers"].records),
        # Vueltas 1 a 25 de dos pilotos, para conservar secuencias completas.
        "laps": [
            r
            for r in base["laps"].records
            if r["driver_number"] in (1, 16) and r["lap_number"] <= 25
        ],
        "stints": pf.trim_fixture(base["stints"].records),
        "pit": pf.trim_fixture(base["pit"].records),
        "race_control": pf.trim_fixture(
            data[safety_key]["race_control"].records, first="SafetyCar"
        ),
        "weather": pf.trim_fixture(
            sorted(data[rain_key]["weather"].records, key=lambda w: -w["rainfall"])
        ),
    }
    for name, records in content.items():
        text = json.dumps(records, ensure_ascii=False, indent=1) + "\n"
        (FIXTURES / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")


def write_not_found_fixtures(data: dict, client: OpenF1Client) -> None:
    """Las dos respuestas 404 que SPEC-001 §5 exige distinguir (CA-07), completas y reales.

    Una es una consulta válida sin resultados (el endpoint ``pit`` de una carrera sin filas);
    la otra, un filtro inválido. Son mensajes de error, no datos de carreras.
    """
    empty = [d["pit"].response for d in data.values() if d["pit"].response.status == 404]
    if len(empty) != 1:
        raise RuntimeError(
            f"Se esperaba una sesión con `pit` vacío en la muestra, hay {len(empty)}"
        )
    invalid = client.get(f"meetings?session_key={BASELINE}")  # de la caché: T5 ya lo pidió
    for name, response in (
        ("not_found_empty_pit", empty[0]),
        ("not_found_invalid_filter_meetings", invalid),
    ):
        kept = {"content-type", "content-length"}
        record = {
            "url": response.url,
            "status": response.status,
            "headers": {k: v for k, v in response.headers.items() if k.lower() in kept},
            "body": response.body.decode("utf-8"),
        }
        text = json.dumps(record, ensure_ascii=False, indent=1) + "\n"
        (FIXTURES / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")


def update_contract(merged: dict[str, list[pf.Record]]) -> None:
    """Reemplaza las tablas de campos del contrato entre sus marcas."""
    if not CONTRACT.exists():
        return
    text = CONTRACT.read_text(encoding="utf-8")
    for endpoint in ENDPOINTS:
        start, end = f"<!-- campos:{endpoint} -->", f"<!-- fin:{endpoint} -->"
        if start in text and end in text:
            head, rest = text.split(start, 1)
            tail = rest.split(end, 1)[1]
            body = field_table(endpoint, merged[endpoint])
            text = f"{head}{start}\n{body}\n{end}{tail}"
    CONTRACT.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    FIXTURES.mkdir(parents=True, exist_ok=True)
    client = OpenF1Client()
    fetches: list[Fetch] = []

    def get(endpoint: str, filters: str) -> Fetch:
        result = fetch(client, endpoint, filters)
        fetches.append(result)
        return result

    seasons = {
        year: {name: get(name, f"year={year}") for name in ("meetings", "sessions")}
        for year in SEASONS
    }
    t1_discovery(seasons, AS_OF)
    sessions = [s for d in seasons.values() for s in d["sessions"].records]
    sample = select_sample(sessions, AS_OF)
    data = {
        key: {name: get(name, f"session_key={key}") for name in SESSION_ENDPOINTS} for key in sample
    }
    merged = {n: [r for k in sample for r in data[k][n].records] for n in SESSION_ENDPOINTS}
    for name in ("meetings", "sessions"):
        merged[name] = [r for d in seasons.values() for r in d[name].records]
    t2_sample(sample, data)
    t4_profile(sample, data, merged, seasons)
    extra = t5_tests(client, sample, data)
    t3_extraction(fetches + extra, client.cache_dir / "_requests.jsonl")
    t6_volume(sample, data, seasons)

    flags = {
        k: pf.race_flags(d["race_control"].records, d["weather"].records) for k, d in data.items()
    }
    rain = [k for k, f in flags.items() if f["rain"]]
    safety = [k for k, f in flags.items() if f["safety_car"] and f["vsc"]]
    if not rain or not safety:
        raise RuntimeError("La muestra necesita una sesión con lluvia y otra con SC y VSC")
    write_fixtures(data, seasons, rain_key=rain[0], safety_key=safety[0])
    write_not_found_fixtures(data, client)
    update_contract(merged)
    print(f"Listo: {len(sample)} sesiones. Resultados en {OUT}")


if __name__ == "__main__":
    main()
