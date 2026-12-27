"""Control del vencimiento del token: sin red ni Databricks reales."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from ingestion.token_check import EXPIRING, OK, UNVERIFIED, TokenInfo, check, days_left, main

NOW = datetime(2026, 12, 27, 12, 7, tzinfo=UTC)
SECRET = "dapi-no-es-un-token-real"
SECRET_ID = hashlib.sha256(SECRET.encode()).hexdigest()


def ms(days: float) -> int:
    return int((NOW + timedelta(days=days)).timestamp() * 1000)


def token(days, token_id="otro", comment=None):
    return TokenInfo(token_id, comment, None if days is None else ms(days))


def test_con_margen_pasa_y_dice_cuando_vence():
    code, message = check([token(80, SECRET_ID)], SECRET, NOW)
    assert code == OK and "vence el 2027-03-17 (en 80 días; reconocido por id)" in message


@pytest.mark.parametrize(
    ("days", "code"), [(14.5, OK), (13.9, EXPIRING), (0.2, EXPIRING), (-1, EXPIRING)]
)
def test_menos_de_14_dias_o_ya_vencido_falla(days, code):
    assert check([token(days, SECRET_ID)], SECRET, NOW)[0] == code


def test_el_umbral_se_puede_cambiar():
    assert check([token(20, SECRET_ID)], SECRET, NOW, min_days=30)[0] == EXPIRING


def test_reconoce_el_token_por_su_identificador_aunque_haya_otros_por_vencer():
    tokens = [token(3, "viejo"), token(80, SECRET_ID), token(5, "otro-mas")]
    assert check(tokens, SECRET, NOW)[0] == OK


def test_si_el_identificador_no_coincide_usa_el_comentario():
    tokens = [token(3, "viejo", "github-actions-pitwall"), token(80, "x", "github-actions-nuevo")]
    code, message = check(tokens, SECRET, NOW, comment="github-actions-nuevo")
    assert code == OK and "reconocido por comentario" in message


def test_sin_forma_de_reconocerlo_no_pasa_en_silencio():
    code, message = check([token(80, "x", "a"), token(3, "y", "b")], SECRET, NOW)
    assert code == UNVERIFIED and "DATABRICKS_TOKEN_COMMENT" in message


def test_dos_tokens_con_el_mismo_comentario_no_se_adivina():
    tokens = [token(80, "x", "dup"), token(3, "y", "dup")]
    assert check(tokens, SECRET, NOW, comment="dup")[0] == UNVERIFIED


def test_un_token_sin_vencimiento_pasa():
    assert days_left(token(None), NOW) is None
    assert days_left(TokenInfo("a", None, -1), NOW) is None
    code, message = check([token(None, SECRET_ID)], SECRET, NOW)
    assert code == OK and "no tiene fecha de vencimiento" in message


class FakeClient:
    def __init__(self, items=(), error=None):
        self.items, self.error = items, error
        self.tokens = SimpleNamespace(list=self._list)

    def _list(self):
        if self.error:
            raise self.error
        return iter(self.items)


def item(days, token_id, comment=None):
    return SimpleNamespace(token_id=token_id, comment=comment, expiry_time=ms(days))


def run(client, env, argv=()):
    return main(list(argv), client, env, now=lambda: NOW)


def test_main_ok_no_imprime_el_token_ni_su_identificador(capsys):
    code = run(FakeClient([item(80, SECRET_ID)]), {"DATABRICKS_TOKEN": SECRET})
    out = capsys.readouterr().out
    assert code == OK and SECRET not in out and SECRET_ID not in out


def test_main_falla_con_error_de_actions_si_vence_pronto(capsys):
    code = run(FakeClient([item(5, SECRET_ID)]), {"DATABRICKS_TOKEN": SECRET})
    out = capsys.readouterr().out
    assert code == EXPIRING and out.startswith("::error::") and SECRET not in out


def test_main_usa_el_comentario_de_la_variable_de_entorno():
    env = {"DATABRICKS_TOKEN": SECRET, "DATABRICKS_TOKEN_COMMENT": "mio"}
    assert run(FakeClient([item(80, "x", "mio")]), env) == OK


def test_main_sin_token_no_controla_nada(capsys):
    assert run(FakeClient(), {}) == UNVERIFIED
    assert "Falta DATABRICKS_TOKEN" in capsys.readouterr().out


def test_main_ante_un_error_de_la_api_informa_el_tipo_y_no_el_mensaje(capsys):
    error = PermissionError("403 https://host-privado.example/api/2.0/token/list")
    code = run(FakeClient(error=error), {"DATABRICKS_TOKEN": SECRET})
    out = capsys.readouterr().out
    assert code == UNVERIFIED and "PermissionError" in out and "host-privado" not in out
