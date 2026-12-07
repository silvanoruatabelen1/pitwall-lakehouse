"""Acceso al volumen de Unity Catalog con el SDK de Databricks (SPEC-001 §4 pasos 2, 6 y 8).

La autenticación la resuelve el SDK: ``DATABRICKS_HOST`` y ``DATABRICKS_TOKEN`` del entorno (en
GitHub Actions, desde los secretos) o, localmente, el perfil de la CLI. Este módulo no lee,
guarda ni imprime ninguno de esos valores.
"""

from __future__ import annotations

import io
from typing import Any, Protocol

from databricks.sdk.errors import NotFound

from ingestion.plan import LANDING_ROOT


class Store(Protocol):
    def check(self) -> None:
        """Falla con claridad si no se puede acceder al volumen (credenciales o ruta)."""

    def read_bytes(self, path: str) -> bytes | None:
        """Contenido del archivo, o ``None`` si no existe."""

    def write_bytes(self, path: str, data: bytes) -> None:
        """Escribe el archivo completo, reemplazando el anterior."""


class StoreError(RuntimeError):
    """Mensaje seguro de mostrar: no incluye el host ni el token."""


class DatabricksVolume:
    def __init__(self, workspace: Any = None) -> None:
        if workspace is None:
            from databricks.sdk import WorkspaceClient

            try:
                workspace = WorkspaceClient()  # credenciales: entorno o perfil de la CLI
            except Exception as exc:
                raise StoreError(
                    f"No pude configurar el acceso a Databricks ({type(exc).__name__}): "
                    "definí DATABRICKS_HOST y DATABRICKS_TOKEN o un perfil de la CLI."
                ) from None
        self._files = workspace.files

    def check(self) -> None:
        try:
            self._files.get_directory_metadata(LANDING_ROOT)
        except Exception as exc:  # el mensaje del SDK puede traer el host: no se reenvía
            raise StoreError(
                f"No pude acceder a {LANDING_ROOT} ({type(exc).__name__}). Revisá las "
                "credenciales de Databricks (secretos en Actions, perfil de la CLI en local) "
                "y que el volumen exista."
            ) from None

    def read_bytes(self, path: str) -> bytes | None:
        try:
            return self._files.download(path).contents.read()
        except NotFound:
            return None

    def write_bytes(self, path: str, data: bytes) -> None:
        self._files.upload(path, io.BytesIO(data), overwrite=True)
