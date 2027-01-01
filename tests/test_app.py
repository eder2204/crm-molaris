import importlib
import sys

import dotenv
import pytest
from flask import Flask

from molaris import create_app
from molaris.config import ConfiguracionInvalida
from tests.conftest import ENTORNO


def test_app_py_expone_app(monkeypatch):
    monkeypatch.setattr(dotenv, "load_dotenv", lambda: None)  # las pruebas no leen .env
    for nombre, valor in ENTORNO.items():
        monkeypatch.setenv(nombre, valor)
    monkeypatch.delitem(sys.modules, "app", raising=False)
    assert isinstance(importlib.import_module("app").app, Flask)


@pytest.mark.parametrize("variable", ENTORNO)
def test_sin_una_variable_no_arranca(variable):
    with pytest.raises(ConfiguracionInvalida, match=variable):
        create_app({**ENTORNO, variable: " "})


def test_pagina_inexistente(client):
    respuesta = client.get("/no-existe")
    assert respuesta.status_code == 404
    assert "No hemos encontrado esa página" in respuesta.text


def test_script_estatico(client):
    assert 'src="/envio.js"' in client.get("/no-existe").text
    respuesta = client.get("/envio.js")
    assert respuesta.status_code == 200
    assert "disabled" in respuesta.text
