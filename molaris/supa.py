"""Acceso a Supabase con la sesión del usuario conectado.

Cada petición crea su cliente y lo guarda en `flask.g`. No hay ningún cliente global:
así RLS se aplica al usuario correcto y las sesiones no se mezclan.
"""

from functools import lru_cache

import httpx
from flask import Flask, current_app, g, session
from supabase import Client, ClientOptions

CLAVE_SESION = "supabase"


@lru_cache(maxsize=1)
def _contexto_tls():
    # Solo certificados, sin datos de sesión: se comparte porque crearlo es lento.
    return httpx.create_ssl_context()


def _http() -> httpx.Client:
    if "http" not in g:
        g.http = httpx.Client(
            timeout=10,
            verify=_contexto_tls(),
            transport=current_app.config.get("TRANSPORTE_HTTP"),  # solo en las pruebas
        )
    return g.http


def crear_cliente(token: str | None = None) -> Client:
    """Cliente con el token indicado o, sin él, con la clave publicable."""
    opciones = ClientOptions(
        headers={"Authorization": f"Bearer {token}"} if token else {},
        auto_refresh_token=False,
        persist_session=False,
        postgrest_client_retry=False,
        httpx_client=_http(),
    )
    return Client(current_app.config["SUPABASE_URL"], current_app.config["SUPABASE_KEY"], opciones)


def db() -> Client:
    """Cliente del usuario conectado en esta petición."""
    if "db" not in g:
        g.db = crear_cliente(session[CLAVE_SESION]["acceso"])
    return g.db


def registrar_cierre(app: Flask) -> None:
    @app.teardown_appcontext
    def cerrar(_error=None):
        g.pop("db", None)
        http = g.pop("http", None)
        if http is not None:
            http.close()
