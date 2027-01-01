"""CRM de la clínica dental ficticia Molaris."""

import os
from collections.abc import Mapping
from pathlib import Path

from flask import Flask, redirect, url_for
from flask_wtf.csrf import CSRFProtect

from . import auth, citas, notas, pacientes
from .config import leer_config
from .errores import registrar_errores
from .horas import fecha, hora
from .seguridad import registrar_cabeceras
from .supa import registrar_cierre

PUBLICO = Path(__file__).resolve().parent.parent / "public"

csrf = CSRFProtect()


def create_app(entorno: Mapping[str, str] | None = None) -> Flask:
    config = leer_config(os.environ if entorno is None else entorno)

    # En Vercel, public/ lo sirve su CDN en la raíz; en local lo hace Flask en la misma ruta.
    app = Flask(__name__, static_folder=PUBLICO, static_url_path="")
    app.config.update(
        SUPABASE_URL=config["SUPABASE_URL"],
        SUPABASE_KEY=config["SUPABASE_KEY"],
        SECRET_KEY=config["FLASK_SECRET_KEY"],
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=bool(os.environ.get("VERCEL")),
        WTF_CSRF_TIME_LIMIT=None,  # válido mientras dure la sesión
    )
    csrf.init_app(app)
    registrar_cabeceras(app)
    registrar_cierre(app)
    registrar_errores(app)
    app.add_template_filter(fecha)
    app.add_template_filter(hora)
    app.register_blueprint(auth.bp)
    app.register_blueprint(pacientes.bp)
    app.register_blueprint(notas.bp)
    app.register_blueprint(citas.bp)

    @app.get("/")
    def inicio():
        return redirect(url_for("pacientes.listado"))

    return app
