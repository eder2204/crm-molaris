import httpx
import pytest
from postgrest.exceptions import APIError

from molaris.errores import traducir
from molaris.supa import db


@pytest.fixture
def client(app):
    @app.get("/consulta")
    def consulta():
        db().table("pacientes").select("*").execute()
        return "ok"

    return app.test_client().entrar()


@pytest.mark.parametrize(
    ("codigo", "mensaje", "esperado"),
    [
        ("23P01", 'violates exclusion constraint "citas_sin_solape"', "hueco ya está ocupado"),
        ("23514", 'violates check constraint "citas_en_horario"', "de 9:00 a 14:00"),
        ("42501", "violates row-level security policy", "No tienes permiso"),
        ("23503", "violates foreign key constraint", "ya no existe"),
    ],
)
def test_traduce_los_errores_conocidos(codigo, mensaje, esperado):
    assert esperado in traducir(APIError({"code": codigo, "message": mensaje}))


def test_error_desconocido_no_muestra_ni_registra_detalles(client, supabase, caplog):
    error = {"code": "XX000", "message": "dato 600111222", "details": "600111222"}
    supabase.responde("GET", "/rest/v1/pacientes", error, estado=400)
    respuesta = client.get("/consulta")
    assert respuesta.status_code == 502
    assert "No se ha podido completar la operación" in respuesta.text
    assert "600111222" not in respuesta.text + caplog.text
    assert "XX000" in caplog.text


def test_token_rechazado_pide_entrar_de_nuevo(client, supabase):
    error = {"code": "PGRST303", "message": "JWT expired"}
    supabase.responde("GET", "/rest/v1/pacientes", error, estado=401)
    respuesta = client.get("/consulta", follow_redirects=True)
    assert respuesta.request.path == "/login"
    assert "Tu sesión ha caducado" in respuesta.text


def test_sin_red(client, supabase):
    supabase.responde("GET", "/rest/v1/pacientes", httpx.ConnectError("sin red"))
    respuesta = client.get("/consulta")
    assert respuesta.status_code == 503
    assert "No se ha podido conectar" in respuesta.text


def test_operacion_rechazada_explica_el_motivo(client, supabase):
    error = {"code": "42501", "message": "violates row-level security policy", "details": "detalle"}
    supabase.responde("GET", "/rest/v1/pacientes", error, estado=403)
    respuesta = client.get("/consulta")
    assert respuesta.status_code == 400
    assert "No tienes permiso" in respuesta.text
    assert "row-level security" not in respuesta.text
    assert "detalle" not in respuesta.text


def test_error_interno_muestra_una_pagina_sin_detalles(app, client):
    # Con TESTING activo, Flask relanza la excepción en lugar de mostrar la página de error.
    app.config["PROPAGATE_EXCEPTIONS"] = False

    @app.get("/fallo")
    def fallo():
        raise RuntimeError("dato 600111222")

    respuesta = client.get("/fallo")
    assert respuesta.status_code == 500
    assert "Ha ocurrido un error inesperado" in respuesta.text
    assert "600111222" not in respuesta.text
