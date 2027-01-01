import httpx
import pytest

from molaris.supa import CLAVE_SESION
from tests.conftest import sesion_supabase

TOKEN = "/auth/v1/token"


def acceso_de(client):
    with client.session_transaction() as sesion:
        return sesion.get(CLAVE_SESION, {}).get("acceso")


def preparar_listado(supabase):
    supabase.responde("GET", "/rest/v1/pacientes", [])


@pytest.mark.parametrize("caduca_en", [-10, 30])
def test_renueva_el_token_caducado_o_a_punto(client, supabase, caduca_en):
    supabase.responde("POST", TOKEN, sesion_supabase("token-nuevo", "refresco-nuevo"))
    preparar_listado(supabase)
    client.entrar(caduca_en=caduca_en)
    assert client.get("/pacientes").status_code == 200
    assert supabase.peticiones[0].url.params["grant_type"] == "refresh_token"
    assert supabase.cuerpo(0) == {"refresh_token": "refresco-a"}
    assert acceso_de(client) == "token-nuevo"


def test_token_vigente_no_se_renueva(client, supabase):
    preparar_listado(supabase)
    assert client.entrar().get("/pacientes").status_code == 200
    assert all(p.url.path != TOKEN for p in supabase.peticiones)


def test_renovacion_rechazada_cierra_la_sesion(client, supabase):
    supabase.responde("POST", TOKEN, {"error_code": "refresh_token_not_found"}, estado=400)
    respuesta = client.entrar(caduca_en=-10).get("/pacientes", follow_redirects=True)
    assert respuesta.request.path == "/login"
    assert "Tu sesión ha caducado" in respuesta.text
    assert acceso_de(client) is None


@pytest.mark.parametrize(
    ("datos", "estado"), [(httpx.ConnectError("sin red"), 0), ({"msg": "rate"}, 429)]
)
def test_fallo_temporal_conserva_la_sesion(client, supabase, datos, estado):
    supabase.responde("POST", TOKEN, datos, estado=estado)
    respuesta = client.entrar(caduca_en=-10).get("/pacientes")
    assert respuesta.status_code == 503
    assert "No se ha podido conectar" in respuesta.text
    assert acceso_de(client) == "token-a"


def test_dos_usuarios_a_la_vez_no_mezclan_sesiones(app, supabase):
    ana, luis = app.test_client(), app.test_client()
    ana.entrar("token-ana", "refresco-ana", caduca_en=-10)
    luis.entrar("token-luis", "refresco-luis")
    supabase.responde("POST", TOKEN, sesion_supabase("token-ana-2"))
    preparar_listado(supabase)
    preparar_listado(supabase)
    ana.get("/pacientes")
    luis.get("/pacientes")
    assert acceso_de(ana) == "token-ana-2"
    assert acceso_de(luis) == "token-luis"


OCHO_HORAS = 8 * 60 * 60


@pytest.mark.parametrize("respuesta_logout", [None, httpx.ConnectError("sin red")])
def test_la_sesion_caduca_a_las_8_horas(client, supabase, respuesta_logout):
    supabase.responde("POST", "/auth/v1/logout", respuesta_logout, estado=204)
    respuesta = client.entrar(hace=OCHO_HORAS).get("/pacientes", follow_redirects=True)
    assert respuesta.request.path == "/login"
    assert "Tu sesión ha caducado" in respuesta.text
    assert acceso_de(client) is None


def test_la_sesion_sigue_abierta_antes_de_las_8_horas(client, supabase):
    preparar_listado(supabase)
    assert client.entrar(hace=OCHO_HORAS - 60).get("/pacientes").status_code == 200


def test_renovar_el_token_no_alarga_las_8_horas(client, supabase):
    supabase.responde("POST", TOKEN, sesion_supabase("token-nuevo"))
    preparar_listado(supabase)
    client.entrar(caduca_en=-10, hace=7 * 60 * 60)
    with client.session_transaction() as sesion:
        inicio = sesion[CLAVE_SESION]["inicio"]
    client.get("/pacientes")
    with client.session_transaction() as sesion:
        assert sesion[CLAVE_SESION]["acceso"] == "token-nuevo"
        assert sesion[CLAVE_SESION]["inicio"] == inicio
