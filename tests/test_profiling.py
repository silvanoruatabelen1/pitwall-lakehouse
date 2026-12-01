"""Tests offline de las funciones de perfilado y del snapshot (S1-CA-01, 03, 04 y 05)."""

import json

import pytest

from exploration import profiling as pf
from exploration.snapshot_latest_race import previous_manifest

LAP = {"session_key": 1, "driver_number": 4}


def laps(*numbers, out=()):
    return [{**LAP, "lap_number": n, "is_pit_out_lap": n in out} for n in numbers]


def test_parse_records_trata_el_404_sin_resultados_como_vacio():
    assert pf.parse_records(404, b'{"detail": "No results found."}') == []


@pytest.mark.parametrize("status,body", [(404, b'{"detail": "Not Found"}'), (401, b"{}")])
def test_parse_records_rechaza_otras_respuestas(status, body):
    with pytest.raises(ValueError):
        pf.parse_records(status, body)


def test_field_profile_cuenta_ausentes_como_nulos():
    profile = pf.field_profile([{"a": 1, "b": None}, {"a": 2.5}])
    assert profile["a"] == {"nulls": 0, "null_pct": 0.0, "types": ["float", "int"]}
    assert profile["b"] == {"nulls": 2, "null_pct": 100.0, "types": []}


def test_compare_fields_y_type_matches():
    assert pf.compare_fields({"a", "x"}, {"a", "b"}) == (["x"], ["b"])
    assert pf.type_matches("double", ["float", "int"])
    assert not pf.type_matches("boolean", ["int"])


def test_duplicados_y_claves_nulas():
    records = [{"k": 1}, {"k": 1}, {"k": 1}, {"k": None}]
    assert pf.count_duplicates(records, ("k",)) == 2
    assert pf.count_null_keys(records, ("k",)) == 1


def test_percentile_y_duration_stats():
    assert pf.percentile([4, 1, 3, 2], 0.5) == 2.5
    stats = pf.duration_stats([{"lap_duration": v} for v in (90.0, 100.0, 300.0, None)])
    assert (stats["n"], stats["max"], stats["out_of_range"]) == (3, 300.0, 1)
    assert pf.duration_stats([]) == {"n": 0}


def test_huecos_solapamientos_y_huerfanas():
    assert pf.lap_gaps(laps(1, 2, 4)) == {(1, 4): [3]}
    stints = [
        {**LAP, "stint_number": 1, "lap_start": 1, "lap_end": 10},
        {**LAP, "stint_number": 2, "lap_start": 10, "lap_end": 20},
        {**LAP, "stint_number": 3, "lap_start": 21, "lap_end": 30},
    ]
    assert len(pf.stint_overlaps(stints)) == 1
    assert pf.orphan_laps(laps(1), []) == 1
    assert pf.orphan_laps(laps(1), [LAP]) == 0


def test_pit_alignment_clasifica_cada_parada():
    rows = laps(9, 10, 11, 20, 21, 30, out=(11, 20))
    pits = [{**LAP, "lap_number": n} for n in (10, 20, 30, 9, None)]
    result = pf.pit_alignment(pits, rows)
    assert result["salida en L+1"] == 1
    assert result["salida en L"] == 1
    assert result["no existe la vuelta L+1"] == 1
    assert result["L+1 existe y no está marcada"] == 1
    assert result["pit sin lap_number"] == 1
    assert pf.pit_out_without_pit(pits, rows) == 1


def test_compare_pit_fields():
    pits = [
        {"pit_duration": 24.0, "lane_duration": 24.0, "stop_duration": 2.5},
        {"pit_duration": 70.0, "lane_duration": 70.0, "stop_duration": None},
    ]
    result = pf.compare_pit_fields(pits)
    assert (result["equal"], result["stop_duration_nulls"], result["lane_over_60"]) == (2, 1, 1)


def test_race_flags_distingue_auto_de_seguridad_y_virtual():
    control = [{"category": "SafetyCar", "message": "VIRTUAL SAFETY CAR DEPLOYED"}]
    assert pf.race_flags(control, [{"rainfall": 0}]) == {
        "red_flag": False,
        "rain": False,
        "vsc": True,
        "safety_car": False,
    }
    control = [{"category": "SafetyCar", "message": "SAFETY CAR DEPLOYED"}, {"flag": "RED"}]
    flags = pf.race_flags(control, [{"rainfall": 1}])
    assert flags["safety_car"] and flags["red_flag"] and flags["rain"] and not flags["vsc"]


def test_lap_count_check_compara_con_el_resultado_oficial():
    results = [{**LAP, "number_of_laps": 3}]
    stints = [{**LAP, "lap_end": 3}]
    row = pf.lap_count_check(laps(1, 2), stints, results)[0]
    assert (row["rows"], row["max_lap"], row["stint_end"], row["official"]) == (2, 2, 3, 3)


def test_hash_canonico_ignora_el_orden():
    a = [{"k": 1, "v": 2}, {"k": 2, "v": 3}]
    b = [{"v": 3, "k": 2}, {"v": 2, "k": 1}]
    assert pf.canonical_sha256(a, ("k",)) == pf.canonical_sha256(b, ("k",))
    assert pf.raw_sha256(json.dumps(a).encode()) != pf.raw_sha256(json.dumps(b).encode())
    assert pf.canonical_sha256(a, ("k",)) != pf.canonical_sha256(a[:1], ("k",))


def test_backfill_estimate():
    assert pf.backfill_estimate(70, 3, 6, 2.5) == {"requests": 426, "minutes": 17.8}


def test_trim_fixture_prioriza_la_categoria():
    records = [{"category": "Flag"}] * 60 + [{"category": "SafetyCar"}]
    trimmed = pf.trim_fixture(records, first="SafetyCar")
    assert len(trimmed) == 50 and trimmed[0]["category"] == "SafetyCar"


def snapshot(raw="r", canonical="c", rows=1, key=1):
    entry = {"raw_sha256": raw, "canonical_sha256": canonical, "rows": rows}
    return {"session_key": key, "endpoints": {"laps": entry}}


def test_compare_snapshots_separa_orden_de_contenido():
    result = pf.compare_snapshots(snapshot(), snapshot(raw="otro"))["laps"]
    assert not result["raw_equal"] and result["content_equal"]
    with pytest.raises(ValueError):
        pf.compare_snapshots(snapshot(), snapshot(key=2))


def test_previous_manifest_toma_el_mas_reciente_de_la_sesion(tmp_path):
    for name, taken in (("7_20260101", "a"), ("7_20260102", "b"), ("8_20260103", "c")):
        (tmp_path / f"t7_snapshot_{name}.json").write_text(json.dumps({"taken_at": taken}))
    assert previous_manifest(tmp_path, 7) == {"taken_at": "b"}
    assert previous_manifest(tmp_path, 9) is None


def test_request_summary_cuenta_reintentos_y_pico_por_ventana():
    entries = [
        {"fetched_at": f"2026-12-01T12:0{m}:00+00:00", "status": 200, "attempt": a}
        for m, a in ((0, 1), (0, 2), (5, 1))
    ]
    summary = pf.request_summary(entries)
    assert (summary["attempts"], summary["retries"], summary["peak_per_window"]) == (3, 1, 2)
