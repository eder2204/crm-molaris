from flask import session

from molaris.supa import CLAVE_SESION, crear_cliente, db


def test_cada_usuario_usa_su_token(app, supabase):
    for token in ("token-a", "token-b", "token-a"):
        supabase.responde("GET", "/rest/v1/servicios", [])
        with app.test_request_context():
            session[CLAVE_SESION] = {"acceso": token}
            db().table("servicios").select("*").execute()
    enviados = [p.headers["Authorization"] for p in supabase.peticiones]
    assert enviados == ["Bearer token-a", "Bearer token-b", "Bearer token-a"]
    assert {p.headers["apikey"] for p in supabase.peticiones} == {"sb_publishable_prueba"}


def test_el_cliente_no_sobrevive_a_la_peticion(app):
    with app.test_request_context():
        session[CLAVE_SESION] = {"acceso": "token-a"}
        primero = db()
        assert db() is primero
    with app.test_request_context():
        session[CLAVE_SESION] = {"acceso": "token-b"}
        assert db() is not primero


def test_sin_usuario_usa_la_clave_publicable(app, supabase):
    supabase.responde("GET", "/rest/v1/servicios", [])
    with app.test_request_context():
        crear_cliente().table("servicios").select("*").execute()
    assert supabase.peticiones[0].headers["Authorization"] == "Bearer sb_publishable_prueba"
