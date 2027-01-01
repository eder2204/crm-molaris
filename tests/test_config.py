import base64
import json
import traceback

import pytest

from molaris import create_app
from molaris.config import ConfiguracionInvalida
from tests.conftest import ENTORNO


def jwt(rol):
    def parte(datos):
        return base64.urlsafe_b64encode(json.dumps(datos).encode()).decode().rstrip("=")

    return f"{parte({'alg': 'HS256'})}.{parte({'role': rol})}.firma"


@pytest.mark.parametrize("clave", ["sb_publishable_abc", jwt("anon")])
def test_clave_publica_arranca(clave):
    assert create_app({**ENTORNO, "SUPABASE_KEY": clave})


@pytest.mark.parametrize(
    "clave",
    ["sb_secret_valor", "  sb_secret_valor", jwt("service_role"), "a.b.c", "otra-cosa"],
)
def test_clave_no_publica_no_arranca_ni_se_muestra(clave):
    with pytest.raises(ConfiguracionInvalida) as error:
        create_app({**ENTORNO, "SUPABASE_KEY": clave})
    traza = "".join(traceback.format_exception(error.value))
    assert "SUPABASE_KEY" in str(error.value)
    assert clave.strip() not in traza


def test_secreto_de_32_caracteres_arranca():
    assert create_app({**ENTORNO, "FLASK_SECRET_KEY": "x" * 32})


@pytest.mark.parametrize(
    ("variable", "valor"),
    [
        ("SUPABASE_URL", "http://molaris.test"),
        ("SUPABASE_URL", "molaris.test"),
        ("SUPABASE_URL", "https://"),
        ("SUPABASE_URL", "https://[molaris"),
        ("FLASK_SECRET_KEY", "z" * 31),
    ],
)
def test_valor_no_valido_no_arranca_ni_se_muestra(variable, valor):
    with pytest.raises(ConfiguracionInvalida) as error:
        create_app({**ENTORNO, variable: valor})
    assert variable in str(error.value)
    if valor != "https://":  # el propio mensaje indica que debe empezar así
        assert valor not in "".join(traceback.format_exception(error.value))
