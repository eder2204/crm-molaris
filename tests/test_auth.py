import httpx
import pytest

from molaris.supa import CLAVE_SESION
from tests.conftest import sesion_supabase

DATOS = {"correo": "recepcion@molaris.test", "contrasena": "clave-de-prueba"}
TOKEN = "/auth/v1/token"
PACIENTES = "/rest/v1/pacientes"


def sesion_de(client):
    with client.session_transaction() as sesion:
        return sesion.get(CLAVE_SESION)


def test_sin_sesion_se_pide_login(client):
    assert client.get("/").location == "/pacientes"
    assert client.get("/pacientes").location == "/login"


def test_login_correcto(client, supabase):
    supabase.responde("POST", TOKEN, sesion_supabase())
    respuesta = client.enviar("/login", DATOS)
    assert respuesta.status_code == 302
    assert respuesta.location == "/pacientes"
    assert supabase.cuerpo()["email"] == DATOS["correo"]
    assert sesion_de(client)["acceso"] == "token-a"
    cookie = respuesta.headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Lax" in cookie


def test_formulario_de_login_funciona_con_su_propio_token(client, supabase):
    """Recorrido completo, con el token CSRF que recibe el navegador."""
    html = client.get("/login").text
    token = html.split('name="csrf_token" value="')[1].split('"')[0]
    supabase.responde("POST", TOKEN, sesion_supabase())
    assert client.post("/login", data={**DATOS, "csrf_token": token}).location == "/pacientes"
    # Segundo envío del mismo formulario
    supabase.responde("GET", PACIENTES, [])
    segundo = client.post("/login", data={**DATOS, "csrf_token": token}, follow_redirects=True)
    assert segundo.request.path == "/pacientes"
    assert 'role="status"' not in segundo.text and 'role="alert"' not in segundo.text
    assert [p.url.path for p in supabase.peticiones] == [TOKEN, PACIENTES]


@pytest.mark.parametrize("csrf", ["", "no-valido"])
def test_segundo_login_con_csrf_no_valido_tampoco_muestra_error(client, supabase, csrf):
    supabase.responde("GET", PACIENTES, [])
    client.entrar()
    respuesta = client.post("/login", data={**DATOS, "csrf_token": csrf}, follow_redirects=True)
    assert respuesta.request.path == "/pacientes"
    assert 'role="status"' not in respuesta.text
    assert [p.url.path for p in supabase.peticiones] == [PACIENTES]


def test_login_con_sesion_redirige(client):
    assert client.entrar().get("/login").location == "/pacientes"


@pytest.mark.parametrize("destino", ["https://ejemplo.com", "//ejemplo.com", "/\\ejemplo.com"])
def test_login_ignora_cualquier_destino(client, supabase, destino):
    supabase.responde("POST", TOKEN, sesion_supabase())
    respuesta = client.enviar("/login", {**DATOS, "next": destino}, query_string={"next": destino})
    assert respuesta.location == "/pacientes"
    # Y también con la sesión ya iniciada
    assert client.get("/login", query_string={"next": destino}).location == "/pacientes"


def test_credenciales_incorrectas(client, supabase):
    error = {"error_code": "invalid_credentials", "msg": "Invalid login credentials"}
    supabase.responde("POST", TOKEN, error, estado=400)
    respuesta = client.enviar("/login", DATOS)
    assert respuesta.status_code == 401
    assert "Correo o contraseña incorrectos" in respuesta.text
    assert DATOS["correo"] in respuesta.text
    assert DATOS["contrasena"] not in respuesta.text
    assert sesion_de(client) is None


@pytest.mark.parametrize(
    ("datos", "estado", "mensaje"),
    [
        ({"msg": "rate"}, 429, "Demasiados intentos"),
        (httpx.ConnectError("sin red"), 0, "No se ha podido conectar"),
    ],
)
def test_login_con_fallos_del_servicio(client, supabase, datos, estado, mensaje):
    supabase.responde("POST", TOKEN, datos, estado=estado)
    assert mensaje in client.enviar("/login", DATOS).text


def test_login_vacio_no_llama_a_supabase(client):
    assert "Escribe tu correo y tu contraseña" in client.enviar("/login").text


def test_login_sin_csrf(client, supabase):
    respuesta = client.post("/login", data=DATOS, follow_redirects=True)
    assert "La página había caducado" in respuesta.text
    assert supabase.peticiones == []


def test_logout_y_doble_envio(client, supabase):
    supabase.responde("GET", PACIENTES, [])
    supabase.responde("POST", "/auth/v1/logout", estado=204)
    client.entrar()
    token = client.get("/login", follow_redirects=True).text
    token = token.split('name="csrf_token" value="')[1].split('"')[0]
    assert client.post("/logout", data={"csrf_token": token}).location == "/login"
    assert sesion_de(client) is None
    assert supabase.peticiones[-1].headers["Authorization"] == "Bearer token-a"
    assert supabase.peticiones[-1].url.params["scope"] == "local"
    segundo = client.post("/logout", data={"csrf_token": token}, follow_redirects=True)
    assert segundo.request.path == "/login"
    assert 'role="status"' not in segundo.text


def test_logout_sin_red_cierra_la_sesion_local(client, supabase):
    supabase.responde("POST", "/auth/v1/logout", httpx.ConnectError("sin red"))
    client.entrar().enviar("/logout")
    assert sesion_de(client) is None


def test_logout_con_token_caducado_tambien_revoca_la_sesion(client, supabase):
    supabase.responde("POST", TOKEN, sesion_supabase("token-nuevo"))
    supabase.responde("POST", "/auth/v1/logout", estado=204)
    assert client.entrar(caduca_en=-10).enviar("/logout").location == "/login"
    assert supabase.peticiones[-1].headers["Authorization"] == "Bearer token-nuevo"
    assert sesion_de(client) is None


def test_paginas_con_sesion_no_se_guardan_en_cache(client):
    client.entrar()
    assert client.get("/login").headers["Cache-Control"] == "no-store"
