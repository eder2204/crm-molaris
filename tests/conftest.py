"""Supabase simulado: la librería es la real, pero las peticiones HTTP no salen del proceso."""

import json
import time
from collections import defaultdict, deque

import httpx
import pytest
from flask.testing import FlaskClient
from itsdangerous import URLSafeTimedSerializer

from molaris import create_app
from molaris.supa import CLAVE_SESION

ENTORNO = {
    "SUPABASE_URL": "https://molaris.test",
    "SUPABASE_KEY": "sb_publishable_prueba",
    "FLASK_SECRET_KEY": "solo-para-pruebas-sin-valor-real-0123456789",
}


class SupabaseFalso:
    """Devuelve las respuestas preparadas, en orden, y anota las peticiones recibidas."""

    def __init__(self):
        self.peticiones: list[httpx.Request] = []
        self.inesperadas: list[str] = []
        self._respuestas = defaultdict(deque)

    def responde(self, metodo, ruta, datos=None, estado=200, cabeceras=None):
        """`datos` puede ser también una excepción de httpx, para simular un fallo de red."""
        self._respuestas[metodo, ruta].append((datos, estado, cabeceras))

    def atender(self, peticion: httpx.Request) -> httpx.Response:
        self.peticiones.append(peticion)
        cola = self._respuestas[peticion.method, peticion.url.path]
        if not cola:
            self.inesperadas.append(f"{peticion.method} {peticion.url}")
            return httpx.Response(500, json={"message": "petición no prevista"})
        datos, estado, cabeceras = cola.popleft()
        if isinstance(datos, Exception):
            raise datos
        if datos is None:
            return httpx.Response(estado, headers=cabeceras)
        return httpx.Response(estado, json=datos, headers=cabeceras)

    def pendientes(self):
        return [clave for clave, cola in self._respuestas.items() if cola]

    def cuerpo(self, indice=-1):
        return json.loads(self.peticiones[indice].content)


def sesion_supabase(acceso="token-a", refresco="refresco-a"):
    """Respuesta de Supabase Auth al entrar o renovar la sesión."""
    return {
        "access_token": acceso,
        "refresh_token": refresco,
        "token_type": "bearer",
        "expires_in": 3600,
        "user": {
            "id": "00000000-0000-4000-8000-000000000001",
            "aud": "authenticated",
            "email": "recepcion@molaris.test",
            "app_metadata": {},
            "user_metadata": {},
            "created_at": "2026-01-01T00:00:00Z",
        },
    }


class ClienteDePruebas(FlaskClient):
    def entrar(self, acceso="token-a", refresco="refresco-a", caduca_en=3600, hace=0):
        """Inicia sesión sin pasar por el formulario. `hace`: segundos desde el login."""
        with self.session_transaction() as sesion:
            sesion[CLAVE_SESION] = {
                "acceso": acceso,
                "refresco": refresco,
                "caduca": int(time.time()) + caduca_en,
                "inicio": int(time.time()) - hace,
            }
        return self

    def enviar(self, ruta, datos=None, **opciones):
        """POST con un token CSRF válido: la protección sigue activa en las pruebas."""
        with self.session_transaction() as sesion:
            semilla = sesion.setdefault("csrf_token", "semilla")
        firmador = URLSafeTimedSerializer(ENTORNO["FLASK_SECRET_KEY"], salt="wtf-csrf-token")
        return self.post(
            ruta, data={**(datos or {}), "csrf_token": firmador.dumps(semilla)}, **opciones
        )


@pytest.fixture
def supabase():
    falso = SupabaseFalso()
    yield falso
    assert falso.inesperadas == []
    assert falso.pendientes() == []


@pytest.fixture
def app(supabase):
    app = create_app(ENTORNO)
    app.config["TESTING"] = True
    app.config["TRANSPORTE_HTTP"] = httpx.MockTransport(supabase.atender)
    app.test_client_class = ClienteDePruebas
    return app


@pytest.fixture
def client(app):
    return app.test_client()
