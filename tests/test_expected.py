"""Conteo esperado en Bronze a partir del manifiesto que escribe el extractor."""

from ingestion.manifest import Entry, dump_manifest
from ingestion.openf1_urls import Outcome
from pitwall.expected import BY_KEY, BY_PATH, expected_files, expected_rows


def entry(
    endpoint="laps", session_key=1, count=10, status=Outcome.SUCCEEDED, path="a", season=2024
):
    return Entry(
        season=season,
        endpoint=endpoint,
        session_key=session_key,
        status=status,
        record_count=count,
        bytes=1,
        sha256=None,
        path=path,
        extracted_at="2026-12-10T00:00:00+00:00",
        api_url="https://example.test",
        run_id="r",
    )


def test_sums_succeeded_lines_per_endpoint():
    manifest = dump_manifest(
        [
            entry(session_key=1, count=10, path="a"),
            entry(session_key=2, count=5, path="b"),
            entry(endpoint="pit", count=3, path="c"),
        ]
    )
    assert expected_rows(manifest) == {"laps": 15, "pit": 3}
    assert expected_files(manifest) == {"a", "b", "c"}


def test_a_rewritten_file_counts_once_with_its_last_record_count():
    manifest = dump_manifest(
        [
            entry(endpoint="sessions", session_key=None, count=23, path="s"),
            entry(endpoint="sessions", session_key=None, count=24, path="s"),
        ]
    )
    assert expected_rows(manifest, BY_PATH) == {"sessions": 24}
    assert expected_rows(manifest, BY_KEY) == {"sessions": 24}


def test_after_force_bronze_keeps_both_files_but_the_key_keeps_the_last():
    manifest = dump_manifest([entry(count=10, path="part-0000"), entry(count=11, path="part-run2")])
    assert expected_rows(manifest, BY_PATH) == {"laps": 21}
    assert expected_rows(manifest, BY_KEY) == {"laps": 11}


def test_a_later_empty_extraction_leaves_the_key_without_rows():
    """Un 200 con lista vacía es la última extracción aunque no escriba archivo. Bronze, que sólo
    agrega, conserva el anterior."""
    manifest = dump_manifest([entry(count=10, path="a"), entry(count=0, path=None)])
    assert expected_rows(manifest, BY_KEY) == {"laps": 0}
    assert expected_rows(manifest, BY_PATH) == {"laps": 10}


def test_ignores_attempts_without_a_file():
    manifest = dump_manifest(
        [
            entry(count=10, path="a"),
            entry(count=0, status=Outcome.FAILED, path=None),
            entry(session_key=2, count=0, status=Outcome.EMPTY, path=None),
            entry(session_key=3, count=0, path=None),  # 200 con lista vacía: no hay archivo
        ]
    )
    assert expected_rows(manifest) == {"laps": 10}
    assert expected_rows("") == {}
