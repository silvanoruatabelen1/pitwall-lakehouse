"""Acceso al volumen con el SDK de Databricks, con un cliente falso (sin red ni credenciales)."""

import io

import pytest
from databricks.sdk.errors import NotFound

from ingestion.plan import LANDING_ROOT
from ingestion.store import DatabricksVolume, StoreError

SECRET_HOST = "https://workspace-secreto.example.test"


class FakeFiles:
    def __init__(self):
        self.objects, self.uploads = {}, []
        self.fail_with = None

    def get_directory_metadata(self, directory_path):
        if self.fail_with:
            raise self.fail_with
        self.directory = directory_path

    def download(self, file_path):
        if file_path not in self.objects:
            raise NotFound(f"{SECRET_HOST}/{file_path}")
        return type("Download", (), {"contents": io.BytesIO(self.objects[file_path])})()

    def upload(self, file_path, contents, *, overwrite=None):
        self.uploads.append((file_path, overwrite))
        self.objects[file_path] = contents.read()


class FakeWorkspace:
    def __init__(self):
        self.files = FakeFiles()


def test_escribe_el_objeto_completo_reemplazando_el_anterior():
    workspace = FakeWorkspace()
    volume = DatabricksVolume(workspace)
    volume.write_bytes("/Volumes/x/a.jsonl", b"uno\n")
    volume.write_bytes("/Volumes/x/a.jsonl", b"uno\ndos\n")
    assert workspace.files.objects["/Volumes/x/a.jsonl"] == b"uno\ndos\n"
    assert all(overwrite is True for _, overwrite in workspace.files.uploads)


def test_lee_lo_escrito_y_devuelve_none_si_no_existe():
    volume = DatabricksVolume(FakeWorkspace())
    volume.write_bytes("/Volumes/x/a", b"datos")
    assert volume.read_bytes("/Volumes/x/a") == b"datos"
    assert volume.read_bytes("/Volumes/x/no-existe") is None


def test_check_verifica_la_raiz_de_landing():
    workspace = FakeWorkspace()
    DatabricksVolume(workspace).check()
    assert workspace.files.directory == LANDING_ROOT


def test_check_falla_con_un_mensaje_que_no_filtra_el_host():
    workspace = FakeWorkspace()
    workspace.files.fail_with = PermissionError(f"401 en {SECRET_HOST} con token xyz")
    with pytest.raises(StoreError) as caught:
        DatabricksVolume(workspace).check()
    message = str(caught.value)
    assert "PermissionError" in message and LANDING_ROOT in message
    assert SECRET_HOST not in message and "xyz" not in message
    assert caught.value.__cause__ is None  # tampoco por la cadena de excepciones


def test_sin_credenciales_el_constructor_falla_sin_detalles_del_sdk(monkeypatch, tmp_path):
    for name in ("DATABRICKS_HOST", "DATABRICKS_TOKEN", "DATABRICKS_CONFIG_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DATABRICKS_CONFIG_FILE", str(tmp_path / "no-existe.cfg"))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    # El SDK puede construir el cliente sin credenciales y fallar recién al usarlo: en ese caso
    # `check` es quien traduce el error. Cualquiera de los dos caminos debe dar un StoreError.
    with pytest.raises(StoreError):
        DatabricksVolume().check()
