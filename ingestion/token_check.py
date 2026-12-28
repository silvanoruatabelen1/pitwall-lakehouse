"""Control del vencimiento del token de Databricks que usa Actions (SPEC-002, S6).

    python -m ingestion.token_check --min-days 14

Databricks Free Edition no tiene principal de servicio ni OAuth M2M a mano y los tokens personales
vencen, así que la corrida semanal mira cuánto le queda al suyo y falla *después* de haber
procesado los datos si le quedan pocos días. Nunca imprime el token ni su identificador: sólo la
fecha de vencimiento.

El token en uso se reconoce por su identificador (el SHA-256 del propio token, que es el
``token_id`` que lista la API) o, si el identificador no coincide, por su comentario
(``DATABRICKS_TOKEN_COMMENT`` o ``--comment``). Sin ninguna de las dos pistas no se puede saber cuál
es y la corrida falla igual: un control que no controla no debe pasar en silencio.

Códigos de salida: 0 con margen, 1 vence pronto, 2 no se pudo verificar.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

DEFAULT_MIN_DAYS = 14
OK, EXPIRING, UNVERIFIED = 0, 1, 2


@dataclass(frozen=True)
class TokenInfo:
    token_id: str | None
    comment: str | None
    expiry_ms: int | None  # milisegundos desde la época; ausente o negativo: no vence


def from_sdk(item: Any) -> TokenInfo:
    return TokenInfo(item.token_id, item.comment, item.expiry_time)


def find_current(
    tokens: Sequence[TokenInfo], token_value: str, comment: str | None = None
) -> tuple[TokenInfo | None, str]:
    """El token que se está usando y cómo se lo reconoció (`id`, `comentario` o `ninguno`)."""
    digest = hashlib.sha256(token_value.encode("utf-8")).hexdigest()
    by_id = [t for t in tokens if t.token_id and t.token_id.lower() == digest]
    if len(by_id) == 1:
        return by_id[0], "id"
    by_comment = [t for t in tokens if comment and t.comment == comment]
    if len(by_comment) == 1:
        return by_comment[0], "comentario"
    return None, "ninguno"


def days_left(token: TokenInfo, now: datetime) -> float | None:
    """Días que le quedan, o `None` si no vence."""
    if token.expiry_ms is None or token.expiry_ms < 0:
        return None
    return (datetime.fromtimestamp(token.expiry_ms / 1000, UTC) - now).total_seconds() / 86400


def check(
    tokens: Sequence[TokenInfo],
    token_value: str,
    now: datetime,
    min_days: int = DEFAULT_MIN_DAYS,
    comment: str | None = None,
) -> tuple[int, str]:
    """Código de salida y mensaje."""
    token, how = find_current(tokens, token_value, comment)
    if token is None:
        return UNVERIFIED, (
            "No pude saber cuál de los tokens del usuario es el de esta corrida (ni por "
            "identificador ni por comentario): el vencimiento no se está controlando. Definí la "
            "variable DATABRICKS_TOKEN_COMMENT del repositorio con el comentario del token."
        )
    left = days_left(token, now)
    if left is None:
        return OK, "El token en uso no tiene fecha de vencimiento."
    expires = datetime.fromtimestamp(token.expiry_ms / 1000, UTC)  # type: ignore[operator]
    detail = f"vence el {expires:%Y-%m-%d} (en {left:.0f} días; reconocido por {how})"
    if left < min_days:
        return EXPIRING, (
            f"El token de Databricks {detail}: menos de {min_days} días. Creá uno nuevo y cargalo "
            "en el secreto DATABRICKS_TOKEN antes de esa fecha."
        )
    return OK, f"El token de Databricks {detail}."


def main(
    argv: Sequence[str] | None = None,
    client: Any | None = None,
    env: dict[str, str] | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    parser = argparse.ArgumentParser(prog="python -m ingestion.token_check", description=__doc__)
    parser.add_argument("--min-days", type=int, default=DEFAULT_MIN_DAYS)
    parser.add_argument("--comment", default=None)
    args = parser.parse_args(argv)
    env = dict(os.environ) if env is None else env
    token_value = env.get("DATABRICKS_TOKEN", "")
    if not token_value:
        print("::error::Falta DATABRICKS_TOKEN: no hay token que controlar")
        return UNVERIFIED
    try:
        if client is None:
            from databricks.sdk import WorkspaceClient

            client = WorkspaceClient()
        tokens = [from_sdk(item) for item in client.tokens.list()]
    except Exception as exc:  # el mensaje del SDK puede traer el host: sólo el tipo
        print(
            f"::error::No pude leer los tokens del workspace ({type(exc).__name__}). Si el token "
            "tiene alcances limitados, necesita el de `authentication`."
        )
        return UNVERIFIED
    comment = args.comment or env.get("DATABRICKS_TOKEN_COMMENT") or None
    code, message = check(tokens, token_value, now(), args.min_days, comment)
    print(message if code == OK else f"::error::{message}")
    return code


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main())
