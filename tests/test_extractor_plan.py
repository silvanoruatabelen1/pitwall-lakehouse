"""Lógica pura del extractor: serialización, manifiesto, pendientes y plazos (SPEC-001 §4 y §5)."""

import gzip
import json
from datetime import UTC, datetime, timedelta, timezone

import pytest
from conftest import NOW, session_record

from ingestion.extract import from_jsonl_gz, parse_records, sha256_hex, to_jsonl_gz
from ingestion.manifest import (
    EXHAUSTED_REASON,
    Entry,
    ManifestError,
    dump_manifest,
    empty_streak,
    history_by_key,
    last_success,
    parse_manifest,
)
from ingestion.openf1_urls import Outcome
from ingestion.plan import (
    LANDING_ROOT,
    MAX_EMPTY_RUNS,
    Pair,
    current_seasons,
    discover_races,
    is_pending,
    outcome_for_empty,
    pairs_for,
    retry_exhausted,
)

END = NOW - timedelta(days=2)
LAPS = Pair("laps", 2024, 9158, END)


def entry(status, pair=LAPS, when=None, reason=None, sha="abc"):
    return Entry(
        season=pair.season,
        endpoint=pair.endpoint,
        session_key=pair.session_key,
        status=status,
        record_count=1 if status == Outcome.SUCCEEDED else 0,
        bytes=10,
        sha256=sha,
        path=None,
        extracted_at=(when or NOW).isoformat(timespec="seconds"),
        api_url=pair.url,
        run_id="r",
        reason=reason,
    )


# --- serialización -----------------------------------------------------------------------------
def test_jsonl_gz_ida_y_vuelta_sin_cambiar_los_datos():
    records = [{"lap": 1, "t": 91.234, "x": None, "n": "ñ"}, {"lap": 2, "seg": [2048, 2049]}]
    assert from_jsonl_gz(to_jsonl_gz(records)) == records


def test_jsonl_es_una_linea_por_registro():
    text = gzip.decompress(to_jsonl_gz([{"a": 1}, {"a": 2}])).decode()
    assert text.splitlines() == ['{"a":1}', '{"a":2}']


def test_el_gzip_es_determinista():
    # mtime=0: dos corridas con el mismo contenido producen los mismos bytes.
    assert to_jsonl_gz([{"a": 1}]) == to_jsonl_gz([{"a": 1}])


def test_sha256_es_el_del_cuerpo_crudo():
    assert sha256_hex(b"[]") == "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945"


@pytest.mark.parametrize("body", [b'{"detail": "x"}', b"[1, 2]", b'"texto"'])
def test_una_estructura_inesperada_se_rechaza(body):
    with pytest.raises(ValueError, match="lista de objetos"):
        parse_records(body)


def test_parse_records_acepta_la_lista_vacia():
    assert parse_records(b"[]") == []


# --- manifiesto --------------------------------------------------------------------------------
def test_el_manifiesto_se_escribe_y_se_lee_igual():
    entries = [entry(Outcome.SUCCEEDED), entry(Outcome.EMPTY, reason="x")]
    assert parse_manifest(dump_manifest(entries)) == entries


def test_una_linea_corrupta_detiene_la_lectura():
    with pytest.raises(ManifestError, match="línea 2"):
        parse_manifest(dump_manifest([entry(Outcome.SUCCEEDED)]) + "{no es json\n")


def test_un_estado_desconocido_es_un_manifiesto_corrupto():
    line = json.loads(entry(Outcome.SUCCEEDED).to_json()) | {"status": "QUIZAS"}
    with pytest.raises(ManifestError):
        parse_manifest(json.dumps(line))


def test_historial_por_par_y_ultimo_exito():
    first, second = entry(Outcome.FAILED), entry(Outcome.SUCCEEDED)
    history = history_by_key([first, second, entry(Outcome.EMPTY, pair=Pair("pit", 2024, 9158))])
    assert history[LAPS.key] == [first, second]
    assert last_success(history[LAPS.key]) == second
    assert last_success([first]) is None


def test_la_racha_cuenta_empty_y_el_failed_por_plazo_agotado():
    exhausted = entry(Outcome.FAILED, reason=EXHAUSTED_REASON)
    assert empty_streak([entry(Outcome.SUCCEEDED), entry(Outcome.EMPTY), exhausted]) == 2
    assert empty_streak([entry(Outcome.EMPTY), entry(Outcome.FAILED, reason="HTTP 500")]) == 0
    assert empty_streak([]) == 0


# --- rutas y URL -------------------------------------------------------------------------------
def test_rutas_de_destino_segun_la_spec():
    base = f"{LANDING_ROOT}/openf1"
    assert (
        LAPS.landing_path("local-20261207T120000Z")
        == f"{base}/endpoint=laps/season=2024/session_key=9158/part-local-20261207T120000Z.json.gz"
    )
    assert (
        Pair("meetings", 2024).landing_path("17234567890-1")
        == f"{base}/endpoint=meetings/season=2024/part-17234567890-1.json.gz"
    )
    assert (
        Pair("sessions", 2024).landing_path("77-1")
        == f"{base}/endpoint=sessions/season=2024/part-77-1.json.gz"
    )


def test_las_url_salen_de_las_plantillas():
    assert LAPS.url == "https://api.openf1.org/v1/laps?session_key=9158"
    assert Pair("meetings", 2024).url == "https://api.openf1.org/v1/meetings?year=2024"
    assert (
        Pair("sessions", 2024).url
        == "https://api.openf1.org/v1/sessions?session_name=Race&year=2024"
    )


# --- descubrimiento ----------------------------------------------------------------------------
def test_solo_se_eligen_carreras_no_canceladas_terminadas_hace_24_h():
    records = [
        session_record(1),
        session_record(2, name="Sprint"),
        session_record(3, cancelled=True),
        session_record(4, end=NOW - timedelta(hours=23)),
        session_record(5, end=NOW - timedelta(hours=24)),
        {**session_record(6), "date_end": None},
        session_record(7, name="Qualifying"),
    ]
    races, rejected = discover_races(records, NOW)
    assert sorted(r.session_key for r in races) == [1, 5]
    assert rejected == {
        3: "está cancelada",
        4: "terminó hace menos de 24 h",
        6: "no trae date_end",
    }


def test_las_carreras_salen_en_orden_de_fecha():
    records = [
        session_record(9, end=NOW - timedelta(days=5)),
        session_record(8, end=NOW - timedelta(days=9)),
    ]
    assert [r.session_key for r in discover_races(records, NOW)[0]] == [8, 9]


def test_pares_de_una_temporada_respetan_los_endpoints_pedidos():
    races = discover_races([session_record(1)], NOW)[0]
    pairs = pairs_for(2024, races, ("laps", "meetings"))
    assert [(p.endpoint, p.session_key) for p in pairs] == [("meetings", None), ("laps", 1)]
    assert [p.endpoint for p in pairs_for(2024, races, ("laps",))] == ["laps"]


# --- pendientes --------------------------------------------------------------------------------
def test_sin_historial_es_pendiente():
    assert is_pending(LAPS, [])


def test_succeeded_no_es_pendiente_salvo_force():
    history = [entry(Outcome.SUCCEEDED)]
    assert not is_pending(LAPS, history)
    assert is_pending(LAPS, history, force=True)


def test_failed_siempre_es_pendiente():
    assert is_pending(LAPS, [entry(Outcome.FAILED, reason="HTTP 500")])


def test_empty_dentro_del_plazo_es_pendiente():
    assert is_pending(LAPS, [entry(Outcome.EMPTY)] * (MAX_EMPTY_RUNS - 1))


def test_empty_confirmado_por_corridas_deja_de_ser_pendiente():
    assert not is_pending(LAPS, [entry(Outcome.EMPTY)] * MAX_EMPTY_RUNS)


def test_empty_confirmado_por_siete_dias_deja_de_ser_pendiente():
    late = entry(Outcome.EMPTY, when=END + timedelta(days=7))
    assert not is_pending(LAPS, [late])
    assert is_pending(LAPS, [entry(Outcome.EMPTY, when=END + timedelta(days=6))])


def test_un_catalogo_no_tiene_plazo_de_dias_solo_de_corridas():
    meetings = Pair("meetings", 2024)
    assert is_pending(
        meetings, [entry(Outcome.EMPTY, pair=meetings, when=NOW - timedelta(days=99))]
    )
    assert not is_pending(meetings, [entry(Outcome.EMPTY, pair=meetings)] * MAX_EMPTY_RUNS)


def test_meetings_se_vuelve_a_pedir_si_sessions_cambio_despues():
    meetings = Pair("meetings", 2024)
    history = [entry(Outcome.SUCCEEDED, pair=meetings, when=NOW - timedelta(days=7))]
    assert is_pending(meetings, history, catalog_changed_at=NOW)
    assert not is_pending(meetings, history, catalog_changed_at=NOW - timedelta(days=8))
    assert not is_pending(meetings, history, catalog_changed_at=None)


# --- 404 y plazo -------------------------------------------------------------------------------
def test_un_404_dentro_del_plazo_es_empty_en_cualquier_endpoint():
    assert outcome_for_empty(LAPS, [], NOW) == Outcome.EMPTY
    assert outcome_for_empty(Pair("pit", 2024, 9158, END), [], NOW) == Outcome.EMPTY


def test_agotado_el_plazo_los_obligatorios_fallan_y_los_demas_se_confirman():
    pit = Pair("pit", 2024, 9158, END)
    two_runs = [entry(Outcome.EMPTY, pair=LAPS)] * 2
    assert outcome_for_empty(LAPS, two_runs, NOW) == Outcome.FAILED
    assert outcome_for_empty(pit, [entry(Outcome.EMPTY, pair=pit)] * 2, NOW) == Outcome.EMPTY


def test_agotado_por_dias_aunque_sea_el_primer_intento():
    long_ago = Pair("drivers", 2024, 9158, NOW - timedelta(days=8))
    assert outcome_for_empty(long_ago, [], NOW) == Outcome.FAILED


def test_retry_exhausted_por_corridas_o_por_dias():
    assert retry_exhausted(None, 3, NOW)
    assert not retry_exhausted(None, 2, NOW + timedelta(days=999))
    assert retry_exhausted(END, 1, END + timedelta(days=7))
    assert not retry_exhausted(END, 1, END + timedelta(days=7) - timedelta(seconds=1))


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (datetime(2026, 12, 29, 12, 7, tzinfo=UTC), (2026,)),
        (datetime(2027, 1, 5, 12, 7, tzinfo=UTC), (2026, 2027)),
        (datetime(2027, 1, 31, 23, 59, tzinfo=UTC), (2026, 2027)),
        (datetime(2027, 2, 2, 12, 7, tzinfo=UTC), (2027,)),
        # 31/12 a las 22:00 en Buenos Aires ya es 1/1 en UTC: manda la fecha UTC del cron.
        (datetime(2026, 12, 31, 22, 0, tzinfo=timezone(timedelta(hours=-3))), (2026, 2027)),
    ],
)
def test_current_seasons_suma_la_anterior_sólo_en_enero(now, expected):
    assert current_seasons(now) == expected
