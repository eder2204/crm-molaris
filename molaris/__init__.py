"""CRM de la clínica dental ficticia Molaris."""

import os
from collections.abc import Mapping
from pathlib import Path

from flask import Flask, redirect, render_template, url_for
from flask_wtf.csrf import CSRFProtect

from . import auth, pacientes
from .config import leer_config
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
    app.register_blueprint(auth.bp)
    app.register_blueprint(pacientes.bp)

    @app.get("/")
    def inicio():
        return redirect(url_for("pacientes.listado"))

    @app.errorhandler(404)
    def no_encontrado(_error):
        return render_template("error.html", mensaje="No hemos encontrado esa página."), 404

    @app.errorhandler(500)
    def error_interno(_error):
        mensaje = "Ha ocurrido un error inesperado. Inténtalo de nuevo."
        return render_template("error.html", mensaje=mensaje), 500

    return app
