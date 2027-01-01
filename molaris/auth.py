"""Login y logout con Supabase, y control de acceso al resto de la web."""

import time

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_wtf.csrf import CSRFError
from supabase_auth.errors import AuthApiError, AuthError
from supabase_auth.types import Session

from .supa import CLAVE_SESION, crear_cliente

bp = Blueprint("auth", __name__)

CREDENCIALES_INCORRECTAS = "Correo o contraseña incorrectos."
DEMASIADOS_INTENTOS = "Demasiados intentos. Espera unos minutos y vuelve a probar."
SIN_CONEXION = "No se ha podido conectar con el servicio. Inténtalo de nuevo en unos minutos."


def hay_sesion() -> bool:
    return CLAVE_SESION in session


def guardar_sesion(sesion: Session) -> None:
    session[CLAVE_SESION] = {
        "acceso": sesion.access_token,
        "refresco": sesion.refresh_token,
        "caduca": sesion.expires_at or int(time.time()) + sesion.expires_in,
    }


def exigir_sesion():
    """Para `before_request` de los blueprints privados."""
    if not hay_sesion():
        return redirect(url_for("auth.login"))
    return None


@bp.route("/login", methods=["GET", "POST"])
def login():
    # También cubre el doble envío: el segundo llega con la sesión ya iniciada.
    if hay_sesion():
        return redirect(url_for("pacientes.listado"))
    if request.method == "GET":
        return render_template("login.html", correo="")

    correo = request.form.get("correo", "").strip()
    contrasena = request.form.get("contrasena", "")
    if not correo or not contrasena:
        return _login_fallido("Escribe tu correo y tu contraseña.", correo, 400)

    try:
        respuesta = crear_cliente().auth.sign_in_with_password(
            {"email": correo, "password": contrasena}
        )
    except AuthApiError as error:
        if error.status == 429:
            return _login_fallido(DEMASIADOS_INTENTOS, correo, 429)
        if error.status < 500:
            return _login_fallido(CREDENCIALES_INCORRECTAS, correo, 401)
        return _login_fallido(SIN_CONEXION, correo, 503)
    except AuthError:
        return _login_fallido(SIN_CONEXION, correo, 503)

    guardar_sesion(respuesta.session)
    # Destino fijo: no se lee ningún parámetro, así no hay redirecciones a otras webs.
    return redirect(url_for("pacientes.listado"))


def _login_fallido(mensaje: str, correo: str, estado: int):
    return render_template("login.html", error=mensaje, correo=correo), estado


@bp.post("/logout")
def logout():
    if hay_sesion():
        token = session[CLAVE_SESION]["acceso"]
        session.clear()
        try:
            crear_cliente().auth.admin.sign_out(token, "local")
        except AuthError as error:
            # En este navegador la sesión ya está cerrada.
            current_app.logger.warning("Logout no confirmado: %s", type(error).__name__)
    return redirect(url_for("auth.login"))


@bp.app_errorhandler(CSRFError)
def csrf_no_valido(_error):
    """No se ejecuta nada. Un doble envío de login o logout no muestra ningún aviso."""
    if request.endpoint == "auth.login" and hay_sesion():
        return redirect(url_for("pacientes.listado"))
    if request.endpoint == "auth.logout" and not hay_sesion():
        return redirect(url_for("auth.login"))

    flash("La página había caducado y no se ha guardado nada. Vuelve a intentarlo.")
    if request.url_rule and "GET" in request.url_rule.methods:
        return redirect(request.path)
    return redirect(url_for("pacientes.listado"))
