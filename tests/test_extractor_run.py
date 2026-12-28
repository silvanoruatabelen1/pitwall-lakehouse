"""Corrida completa del extractor con API y volumen falsos (SPEC-001 §7: CA-01, CA-02, CA-04)."""

import json
import re
from datetime import timedelta

import pytest
import requests
from conftest import (
    NOW,
    FakeResponse,
    FakeSession,
    FakeStore,
    FakeTime,
    make_client,
    not_found,
    ok,
    session_record,
)

from ingestion.extract import from_jsonl_gz, sha256_hex
from ingestion.manifest import parse_manifest
from ingestion.openf1_urls import SESSION_ENDPOINTS, build_url
from ingestion.plan import LANDING_ROOT, MANIFEST_PATH
from ingestion.run import ENDPOINT_CHOICES, Options, Run, UsageError, main, make_run_id, parse_args
from ingestion.store import StoreError

SEASON, KEY = 2024, 9158
END = NOW - timedelta(days=2)  # terminó hace 2 días: pasó las 24 h y sigue dentro del plazo de 7
SESSIONS_URL = build_url("sessions", year=SEASON, session_name="Race")
MEETINGS_URL = build_url("meetings", year=SEASON)


def url(endpoint, key=KEY):
    return build_url(endpoint, session_key=key)


def rows(endpoint, key=KEY):
    return [{"session_key": key, "endpoint": endpoint, "n": n} for n in range(3)]


def routes(catalog=None, key=KEY, **overrides):
    """Respuestas de una carrera completa; ``overrides`` reemplaza la cola de un endpoint."""
    catalog = catalog if catalog is not None else [session_record(key, end=END)]
    table = {SESSIONS_URL: [ok(catalog)], MEETINGS_URL: [ok([{"meeting_key": 1}])]}
    table |= {url(name, key): [ok(rows(name, key))] for name in SESSION_ENDPOINTS}
    return table | {url(name, key): queue for name, queue in overrides.items()}


def part(endpoint, key=KEY, run_id="run-1"):
    folder = f"endpoint={endpoint}/season={SEASON}/session_key={key}"
    return f"{LANDING_ROOT}/openf1/{folder}/part-{run_id}.json.gz"


def catalog_part(endpoint, run_id="run-1"):
    return f"{LANDING_ROOT}/openf1/endpoint={endpoint}/season={SEASON}/part-{run_id}.json.gz"


def data_writes(store):
    return [path for path in store.writes if path != MANIFEST_PATH]


def execute(table, store, run_id="run-1", clock=lambda: NOW, **options):
    """Corre una vez. Devuelve (código, sesión HTTP falsa, cliente)."""
    options = {"seasons": (SEASON,), "session_keys": (KEY,)} | options
    fake = FakeTime()
    session = FakeSession(table, fake)
    client = make_client(session, fake)
    code = Run(Options(**options), client, store, run_id, clock).execute()
    return code, session, client


def manifest(store):
    return parse_manifest(store.files[MANIFEST_PATH].decode())


def events_in(out):
    return [json.loads(line) for line in out.splitlines() if line.startswith("{")]


def events(capsys, kind=None):
    parsed = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line]
    return [e for e in parsed if kind is None or e["event"] == kind]


# --- CA-01: una carrera de punta a punta ---
def test_una_carrera_produce_un_archivo_por_endpoint_y_una_linea_succeeded_cada_uno(store):
    code, session, _ = execute(routes(), store)
    assert code == 0
    for name in SESSION_ENDPOINTS:
        assert from_jsonl_gz(store.files[part(name)]) == rows(name)
    assert catalog_part("meetings") in store.files
    assert catalog_part("sessions") in store.files
    lines = manifest(store)
    assert [e.status for e in lines] == ["SUCCEEDED"] * 8
    assert {e.endpoint for e in lines} == {*SESSION_ENDPOINTS, "meetings", "sessions"}
    # Orden de las solicitudes: descubrimiento, catálogo y luego los endpoints de la sesión.
    assert session.calls == [
        SESSIONS_URL,
        MEETINGS_URL,
        *[url(name) for name in SESSION_ENDPOINTS],
    ]


def test_el_manifiesto_registra_conteo_hash_ruta_y_origen(store):
    execute(routes(), store, run_id="77-1")
    laps = next(e for e in manifest(store) if e.endpoint == "laps")
    body = json.dumps(rows("laps")).encode()
    assert (laps.season, laps.session_key, laps.record_count) == (SEASON, KEY, 3)
    assert laps.sha256 == sha256_hex(body)
    assert laps.path == part("laps", run_id="77-1") and laps.bytes == len(store.files[laps.path])
    assert (laps.api_url, laps.run_id, laps.extracted_at) == (url("laps"), "77-1", NOW.isoformat())


def test_el_log_trae_los_campos_de_la_spec_por_par(store, capsys):
    execute(routes(), store)
    pair = next(e for e in events(capsys, "pair") if e["endpoint"] == "laps")
    assert {
        "session_key",
        "endpoint",
        "status",
        "record_count",
        "duration_ms",
        "attempts",
    } <= pair.keys()


def test_solo_se_extraen_los_endpoints_pedidos(store):
    _, session, _ = execute(routes(), store, endpoints=("laps",))
    assert session.calls == [SESSIONS_URL, url("laps")]


def test_un_200_con_lista_vacia_es_succeeded_con_cero_registros_y_sin_archivo(store):
    code, _, _ = execute(routes(weather=[ok([])]), store)
    weather = next(e for e in manifest(store) if e.endpoint == "weather")
    assert (code, weather.status, weather.record_count, weather.path) == (0, "SUCCEEDED", 0, None)
    assert part("weather") not in store.files


# --- CA-02: reejecutar no vuelve a llamar a la API ---
def test_reejecutar_la_misma_carrera_no_hace_ninguna_solicitud(store):
    execute(routes(), store)
    before, written = manifest(store), list(store.writes)
    code, session, client = execute({}, store, run_id="run-2")  # sin rutas: cualquier llamada falla
    assert (code, session.calls, client.request_count) == (0, [], 0)
    assert store.writes == written and manifest(store) == before


def test_sin_session_keys_la_unica_solicitud_es_el_descubrimiento(store):
    execute(routes(), store)
    code, session, _ = execute(
        {SESSIONS_URL: [ok([session_record(KEY, end=END)])]}, store, session_keys=()
    )
    assert (code, session.calls) == (0, [SESSIONS_URL])


def test_un_catalogo_sessions_sin_cambios_no_se_vuelve_a_escribir(store):
    execute(routes(), store)
    written = list(store.writes)
    execute({SESSIONS_URL: [ok([session_record(KEY, end=END)])]}, store, session_keys=())
    assert store.writes == written


def test_una_sesion_nueva_trae_sus_endpoints_y_vuelve_a_pedir_meetings(store):
    execute(routes(), store, run_id="run-1", clock=lambda: NOW)
    new_key = KEY + 1
    catalog = [session_record(KEY, end=END), session_record(new_key, end=END + timedelta(days=1))]
    later = NOW + timedelta(days=1)
    table = routes(catalog, key=new_key)  # sin rutas para la carrera vieja: llamarla falla
    code, session, _ = execute(table, store, run_id="run-2", clock=lambda: later, session_keys=())
    assert code == 0
    assert session.calls == [
        SESSIONS_URL,
        MEETINGS_URL,
        *[url(n, new_key) for n in SESSION_ENDPOINTS],
    ]


def test_si_el_catalogo_guardado_desaparecio_del_volumen_se_vuelve_a_descubrir_y_a_escribir(store):
    execute(routes(), store)
    del store.files[catalog_part("sessions")]
    _, session, _ = execute(
        {SESSIONS_URL: [ok([session_record(KEY, end=END)])]}, store, run_id="r2"
    )
    assert session.calls == [SESSIONS_URL] and catalog_part("sessions", "r2") in store.files
    assert [e.endpoint for e in manifest(store)].count("sessions") == 2


# --- CA-04 y reintento acotado del 404 ---
def test_un_404_se_registra_como_empty_sin_archivo(store):
    code, _, _ = execute(routes(pit=[not_found()]), store)
    pit = next(e for e in manifest(store) if e.endpoint == "pit")
    assert (code, pit.status, pit.record_count, pit.path) == (0, "EMPTY", 0, None)
    assert part("pit") not in store.files


def test_un_empty_se_vuelve_a_pedir_hasta_agotar_las_corridas(store):
    execute(routes(pit=[not_found()]), store)
    for number in (2, 3):
        _, session, _ = execute({url("pit"): [not_found()]}, store, run_id=f"run-{number}")
        assert session.calls == [url("pit")]  # sólo el par vacío, nada más
    _, session, _ = execute({}, store, run_id="run-4")  # confirmado: ya no se pide
    assert session.calls == []
    assert [e.status for e in manifest(store) if e.endpoint == "pit"] == ["EMPTY"] * 3


def test_un_endpoint_obligatorio_sin_resultados_falla_al_agotar_el_plazo(store, capsys):
    execute(routes(laps=[not_found()]), store)
    execute({url("laps"): [not_found()]}, store, run_id="run-2")
    code, _, _ = execute({url("laps"): [not_found()]}, store, run_id="run-3")
    laps = [e for e in manifest(store) if e.endpoint == "laps"]
    assert [e.status for e in laps] == ["EMPTY", "EMPTY", "FAILED"]
    # FAILED por plazo agotado: queda en el manifiesto y no hace fallar la corrida (SPEC-002 §8).
    assert "plazo de reintento" in laps[-1].reason and code == 0
    out = capsys.readouterr().out
    assert "::warning title=Plazo de reintento agotado::laps temporada 2024" in out
    summary = [e for e in events_in(out) if e["event"] == "summary"][-1]  # la tercera corrida
    assert summary["FAILED_PLAZO_AGOTADO"] == 1 and "FAILED" not in summary


def test_un_404_de_una_sesion_vieja_en_un_obligatorio_es_failed_por_plazo_y_no_corta(store):
    old = NOW - timedelta(days=30)
    code, _, _ = execute(routes([session_record(KEY, end=old)], laps=[not_found()]), store)
    laps = next(e for e in manifest(store) if e.endpoint == "laps")
    assert laps.status == "FAILED" and "plazo de reintento" in laps.reason and code == 0


def test_un_failed_transitorio_y_uno_por_plazo_en_la_misma_corrida_siguen_cortando(store):
    old = NOW - timedelta(days=30)
    table = routes([session_record(KEY, end=old)], laps=[not_found()], pit=[FakeResponse(500)])
    code, _, _ = execute(table, store)
    assert code == 1  # el 500 es transitorio: manda la corrida a rojo y no dispara el job


# --- fallas: la corrida continúa con los demás pares ---
def test_un_429_transitorio_se_reintenta_dentro_de_la_corrida(store, capsys):
    code, session, _ = execute(routes(laps=[FakeResponse(429), ok(rows("laps"))]), store)
    assert code == 0 and session.calls.count(url("laps")) == 2
    laps = next(e for e in events(capsys, "pair") if e["endpoint"] == "laps")
    assert (laps["status"], laps["attempts"]) == ("SUCCEEDED", 2)


def test_un_500_persistente_es_failed_y_la_corrida_sigue_con_los_demas(store):
    code, _, _ = execute(routes(stints=[FakeResponse(500, b"boom")]), store)
    by_endpoint = {e.endpoint: e for e in manifest(store)}
    assert code == 1
    assert by_endpoint["stints"].status == "FAILED" and "HTTP 500" in by_endpoint["stints"].reason
    assert by_endpoint["stints"].path is None and part("stints") not in store.files
    assert by_endpoint["pit"].status == by_endpoint["weather"].status == "SUCCEEDED"


def test_un_failed_se_vuelve_a_pedir_en_la_corrida_siguiente(store):
    execute(routes(stints=[FakeResponse(500)]), store)
    code, session, _ = execute({url("stints"): [ok(rows("stints"))]}, store, run_id="run-2")
    assert (code, session.calls) == (0, [url("stints")])
    assert [e.status for e in manifest(store) if e.endpoint == "stints"] == ["FAILED", "SUCCEEDED"]


def test_una_respuesta_que_no_es_json_es_failed_y_no_sube_archivo(store):
    code, _, _ = execute(routes(drivers=[FakeResponse(200, b"<html>mantenimiento</html>")]), store)
    drivers = next(e for e in manifest(store) if e.endpoint == "drivers")
    assert (code, drivers.status, drivers.path) == (1, "FAILED", None)
    assert part("drivers") not in store.files


def test_una_estructura_inesperada_es_failed(store):
    execute(routes(laps=[FakeResponse(200, b'{"detail": "otra cosa"}')]), store)
    laps = next(e for e in manifest(store) if e.endpoint == "laps")
    assert laps.status == "FAILED"


def test_un_error_de_red_persistente_es_failed(store):
    code, _, _ = execute(routes(pit=[requests.ConnectionError("x")]), store)
    pit = next(e for e in manifest(store) if e.endpoint == "pit")
    assert (code, pit.status) == (1, "FAILED") and "ConnectionError" in pit.reason


def test_si_falla_la_subida_el_par_no_queda_como_exitoso(capsys):
    store = FakeStore(fail_on="endpoint=laps")
    code, _, _ = execute(routes(), store)
    laps = next(e for e in manifest(store) if e.endpoint == "laps")
    assert (code, laps.status, laps.path, laps.record_count) == (1, "FAILED", None, 0)
    assert "falla al subir" in laps.reason and "falla simulada" not in laps.reason


# --- --force ---
def test_force_vuelve_a_extraer_con_un_archivo_nuevo_por_corrida(store):
    execute(routes(), store)
    code, session, _ = execute(routes(), store, run_id="run-2", force=True)
    assert code == 0 and len(session.calls) == 8
    assert part("laps") in store.files and part("laps", run_id="run-2") in store.files
    assert manifest(store)[-1].run_id == "run-2" and len(manifest(store)) == 16


def test_force_tambien_vuelve_a_pedir_el_catalogo_de_sesiones(store):
    execute(routes(), store)
    _, session, _ = execute(routes(), store, run_id="run-2", force=True)
    assert session.calls[0] == SESSIONS_URL


# --- ningún archivo se pisa: toda escritura lleva el sufijo de su corrida ---
def paths_of(store, endpoint):
    return [e.path for e in manifest(store) if e.endpoint == endpoint]


def test_un_catalogo_que_cambia_va_a_otro_archivo_y_el_anterior_queda_intacto(store):
    execute(routes(), store)
    first = dict(store.files)
    new_key = KEY + 1
    catalog = [session_record(KEY, end=END), session_record(new_key, end=END + timedelta(days=1))]
    table = routes(catalog, key=new_key)
    table[MEETINGS_URL] = [ok([{"meeting_key": 1}, {"meeting_key": 2}])]
    later = NOW + timedelta(days=1)
    execute(table, store, run_id="run-2", clock=lambda: later, session_keys=())
    for name in ("sessions", "meetings"):
        old, new = catalog_part(name), catalog_part(name, "run-2")
        assert paths_of(store, name) == [old, new]
        assert store.files[old] == first[old] and len(from_jsonl_gz(store.files[new])) == 2
    assert len(data_writes(store)) == len(set(data_writes(store)))


@pytest.mark.parametrize("failure", [FakeResponse(500), not_found()], ids=["failed", "empty"])
def test_reescribir_tras_un_force_sin_datos_no_pisa_el_archivo_anterior(store, failure):
    execute(routes(), store)
    original = store.files[part("laps")]
    execute(routes(laps=[failure]), store, run_id="run-2", force=True)
    newer = rows("laps") + [{"session_key": KEY, "n": 3}]
    _, session, _ = execute({url("laps"): [ok(newer)]}, store, run_id="run-3")  # sin force
    assert session.calls == [url("laps")]
    assert store.files[part("laps")] == original
    assert from_jsonl_gz(store.files[part("laps", run_id="run-3")]) == newer
    assert paths_of(store, "laps") == [part("laps"), None, part("laps", run_id="run-3")]
    assert len(data_writes(store)) == len(set(data_writes(store)))


def test_un_catalogo_ya_cargado_como_part_0000_no_se_toca(store):
    execute(routes(), store, run_id="0000")  # como quedó el volumen antes del sufijo
    legacy = dict(store.files)
    _, session, _ = execute(
        {SESSIONS_URL: [ok([session_record(KEY, end=END)])]}, store, session_keys=()
    )
    assert session.calls == [SESSIONS_URL]  # sin cambios: se lee por el path del manifiesto
    assert store.files == legacy
    changed = [session_record(KEY, end=END), session_record(KEY + 1, end=NOW)]  # aún no elegible
    execute({SESSIONS_URL: [ok(changed)], MEETINGS_URL: [ok([])]}, store, session_keys=())
    old = catalog_part("sessions", "0000")
    assert store.files[old] == legacy[old] and catalog_part("sessions") in store.files


# --- --dry-run ---
def test_dry_run_no_escribe_nada_ni_pide_datos(store, capsys):
    code, session, _ = execute(routes(), store, dry_run=True)
    assert (code, store.writes, store.files) == (0, [], {})
    assert session.calls == [SESSIONS_URL]  # sólo el descubrimiento: sin él no hay plan posible
    plan = events(capsys, "plan")
    assert {e["writes"] for e in plan if e["session_key"]} == {part(n) for n in SESSION_ENDPOINTS}


def test_dry_run_sobre_una_carrera_ya_hecha_no_hace_solicitudes(store, capsys):
    execute(routes(), store)
    capsys.readouterr()
    code, session, client = execute({}, store, run_id="run-2", dry_run=True)
    summary = events(capsys, "summary")[0]
    assert (code, client.request_count, summary["omitidos_ya_extraidos"]) == (0, 0, 7)
    assert "planificados" not in summary


def test_dry_run_con_force_muestra_las_rutas_con_el_sufijo_de_la_corrida(store, capsys):
    execute(routes(), store)
    capsys.readouterr()
    execute(routes(), store, run_id="run-2", dry_run=True, force=True)
    writes = {e["writes"] for e in events(capsys, "plan")}
    assert part("laps", run_id="run-2") in writes


# --- interrupción ---
def test_si_la_corrida_se_interrumpe_el_manifiesto_conserva_lo_ya_extraido(store):
    with pytest.raises(KeyboardInterrupt):
        execute(routes(laps=[KeyboardInterrupt()]), store)
    done = [(e.endpoint, e.status) for e in manifest(store)]
    assert done == [("sessions", "SUCCEEDED"), ("meetings", "SUCCEEDED"), ("drivers", "SUCCEEDED")]
    _, session, _ = execute(routes(), store, run_id="run-2")
    assert url("drivers") not in session.calls  # lo hecho no se repite


# --- validación de --session-keys ---
@pytest.mark.parametrize(
    ("record", "message"),
    [
        (session_record(KEY, cancelled=True), "está cancelada"),
        (session_record(KEY, end=NOW - timedelta(hours=3)), "menos de 24 h"),
        (session_record(KEY, name="Sprint"), "no es una carrera"),
    ],
)
def test_una_session_key_no_elegible_se_rechaza_antes_de_pedir_datos(store, record, message):
    session = FakeSession({SESSIONS_URL: [ok([record])]})
    with pytest.raises(UsageError, match=message):
        Run(
            Options(seasons=(SEASON,), session_keys=(KEY,)),
            make_client(session),
            store,
            "r",
            lambda: NOW,
        ).execute()
    assert session.calls == [SESSIONS_URL]


def test_una_session_key_de_otra_temporada_pedida_es_valida(store):
    other = build_url("sessions", year=2023, session_name="Race")
    table = routes() | {other: [ok([session_record(5, year=2023, end=END)])]}
    table |= {build_url("meetings", year=2023): [ok([{"meeting_key": 9}])]}
    table |= {url(n, 5): [ok(rows(n, 5))] for n in SESSION_ENDPOINTS}
    code, session, _ = execute(table, store, seasons=(SEASON, 2023), session_keys=(KEY, 5))
    assert code == 0 and {url("laps"), url("laps", 5)} <= set(session.calls)


# --- credenciales y CLI ---
def test_un_volumen_inaccesible_falla_antes_de_llamar_a_la_api(capsys):
    class Broken(FakeStore):
        def check(self):
            raise StoreError("No pude acceder al volumen")

    session = FakeSession()
    code = main(["--seasons", "2024"], make_client(session), Broken(), env={})
    assert (code, session.calls) == (2, [])
    assert "No pude acceder" in capsys.readouterr().err


def test_sin_url_de_contacto_no_hay_solicitudes_ni_se_toca_el_volumen(store, capsys):
    code = main(["--seasons", "2024"], client=None, store=store, env={})
    assert (code, store.checked) == (2, False)
    assert "PITWALL_CONTACT" in capsys.readouterr().err


def test_un_manifiesto_corrupto_detiene_la_corrida_sin_llamar_a_la_api(store, capsys):
    store.files[MANIFEST_PATH] = b"esto no es json\n"
    session = FakeSession()
    code = main(["--seasons", "2024"], make_client(session), store, env={})
    assert (code, session.calls) == (2, [])
    assert "Manifiesto corrupto" in capsys.readouterr().err


def test_main_corre_de_punta_a_punta_y_devuelve_el_codigo(store):
    # `main` usa el reloj real: la carrera de prueba (2 días de antigüedad fija) ya es elegible.
    code = main(
        ["--seasons", "2024", "--session-keys", "9158", "--dry-run"],
        make_client(FakeSession({SESSIONS_URL: [ok([session_record(KEY)])]})),
        store,
        env={},
    )
    assert code == 0


def test_argumentos_de_la_cli():
    options = parse_args(
        [
            "--seasons",
            "2023",
            "2024",
            "--session-keys",
            "1",
            "2",
            "--endpoints",
            "laps",
            "pit",
            "--dry-run",
            "--force",
        ]
    )
    assert options == Options((2023, 2024), ("laps", "pit"), (1, 2), True, True)
    defaults = parse_args(["--seasons", "2024"])
    assert (defaults.endpoints, defaults.session_keys, defaults.dry_run) == (
        ENDPOINT_CHOICES,
        (),
        False,
    )


@pytest.mark.parametrize(
    "argv", [[], ["--seasons", "2024", "--endpoints", "car_data"], ["--seasons", "x"]]
)
def test_argumentos_invalidos_se_rechazan(argv):
    with pytest.raises(SystemExit):
        parse_args(argv)


def test_run_id_de_actions_o_local():
    assert make_run_id({"GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2"}, NOW) == "123-2"
    assert make_run_id({"GITHUB_RUN_ID": "123"}, NOW) == "123-1"
    assert make_run_id({}, NOW) == "local-20261207T120000Z"


@pytest.mark.parametrize("env", [{"GITHUB_RUN_ID": "17234567890", "GITHUB_RUN_ATTEMPT": "3"}, {}])
def test_el_run_id_sirve_como_parte_de_un_nombre_de_archivo(env):
    assert re.fullmatch(r"[A-Za-z0-9-]+", make_run_id(env, NOW))


# --- salidas para el workflow (SPEC-002 §3, CA-01 y CA-06) ---
def run_outputs(table, store, **options):
    options = {"seasons": (SEASON,), "session_keys": (KEY,)} | options
    fake = FakeTime()
    run = Run(
        Options(**options), make_client(FakeSession(table, fake), fake), store, "r", lambda: NOW
    )
    code = run.execute()
    return code, run.outputs()


def test_una_carrera_nueva_cuenta_seis_archivos_de_sesion_y_no_los_catalogos(store):
    code, outputs = run_outputs(routes(), store)
    assert code == 0
    assert outputs == {"session_files": len(SESSION_ENDPOINTS), "failed": 0, "failed_deadline": 0}


def test_sin_carreras_nuevas_no_hay_archivos_de_sesion_aunque_cambie_un_catalogo(store):
    run_outputs(routes(), store)
    # El catálogo cambia (otra sesión) pero la carrera ya extraída no suma nada: CA-01.
    changed = [session_record(KEY, end=END), session_record(KEY + 1, name="Qualifying", end=END)]
    code, outputs = run_outputs(
        {SESSIONS_URL: [ok(changed)], MEETINGS_URL: [ok([{"a": 1}])]}, store
    )
    assert code == 0 and outputs["session_files"] == 0


def test_con_empty_dentro_del_plazo_y_un_archivo_nuevo_la_corrida_termina_bien_y_cuenta_el_archivo(
    store,
):
    """SPEC-002 CA-06: un par EMPTY dentro de su plazo no es falla y no impide disparar el job."""
    code, outputs = run_outputs(routes(pit=[not_found()]), store)
    assert code == 0
    assert outputs == {
        "session_files": len(SESSION_ENDPOINTS) - 1,
        "failed": 0,
        "failed_deadline": 0,
    }


def test_un_failed_transitorio_se_cuenta_aparte_de_los_archivos(store):
    code, outputs = run_outputs(routes(stints=[FakeResponse(500)]), store)
    assert code == 1 and outputs["failed"] == 1
    assert outputs["session_files"] == len(SESSION_ENDPOINTS) - 1


def test_main_escribe_las_salidas_en_github_output(store, tmp_path):
    output = tmp_path / "github_output"
    table = routes()
    code = main(
        ["--seasons", "2024", "--session-keys", str(KEY)],
        make_client(FakeSession(table)),
        store,
        env={"GITHUB_OUTPUT": str(output), "GITHUB_RUN_ID": "9"},
    )
    assert code == 0
    assert output.read_text(encoding="utf-8").splitlines() == [
        f"session_files={len(SESSION_ENDPOINTS)}",
        "failed=0",
        "failed_deadline=0",
    ]


def test_main_sin_github_output_no_escribe_nada(store, tmp_path):
    main(
        ["--seasons", "2024", "--session-keys", str(KEY), "--dry-run"],
        make_client(FakeSession({SESSIONS_URL: [ok([session_record(KEY)])]})),
        store,
        env={},
    )
    assert list(tmp_path.iterdir()) == []


def test_current_seasons_toma_el_ano_en_curso():
    options = parse_args(["--current-seasons"], now=lambda: NOW)
    assert options.seasons == (NOW.year,)


def test_current_seasons_no_se_combina_con_seasons_y_alguno_es_obligatorio():
    for argv in (["--current-seasons", "--seasons", "2024"], []):
        with pytest.raises(SystemExit):
            parse_args(argv)
