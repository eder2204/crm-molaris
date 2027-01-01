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

from .errores import SIN_CONEXION, ServicioNoDisponible
from .supa import CLAVE_SESION, crear_cliente

bp = Blueprint("auth", __name__)

CREDENCIALES_INCORRECTAS = "Correo o contraseña incorrectos."
DEMASIADOS_INTENTOS = "Demasiados intentos. Espera unos minutos y vuelve a probar."
SESION_CADUCADA = "Tu sesión ha caducado. Vuelve a entrar."
MARGEN_RENOVACION = 60  # segundos
DURACION_MAXIMA = 8 * 60 * 60  # segundos desde el login, aunque haya actividad


def hay_sesion() -> bool:
    return CLAVE_SESION in session


def guardar_sesion(sesion: Session, inicio: int) -> None:
    """`inicio` es la hora del login: las renovaciones la conservan."""
    session[CLAVE_SESION] = {
        "acceso": sesion.access_token,
        "refresco": sesion.refresh_token,
        "caduca": sesion.expires_at or int(time.time()) + sesion.expires_in,
        "inicio": inicio,
    }


def _por_caducar(datos: dict) -> bool:
    return datos["caduca"] - time.time() <= MARGEN_RENOVACION


def exigir_sesion():
    """Para `before_request` de los blueprints privados."""
    if not hay_sesion():
        return redirect(url_for("auth.login"))
    datos = session[CLAVE_SESION]
    if time.time() - datos.get("inicio", 0) >= DURACION_MAXIMA:
        revocar(datos)
        return cerrar_por_caducidad()
    if not _por_caducar(datos):
        return None

    try:
        respuesta = crear_cliente().auth.refresh_session(datos["refresco"])
    except AuthApiError as error:
        if error.status < 500 and error.status != 429:
            return cerrar_por_caducidad()
        raise ServicioNoDisponible from error
    except AuthError as error:
        raise ServicioNoDisponible from error
    guardar_sesion(respuesta.session, datos["inicio"])
    return None


def revocar(datos: dict) -> None:
    """Cierra la sesión en Supabase. Si falla, en este navegador se cierra igualmente."""
    try:
        auth = crear_cliente().auth
        token = datos["acceso"]
        if _por_caducar(datos):  # Supabase no revoca la sesión con un token caducado
            token = auth.refresh_session(datos["refresco"]).session.access_token
        auth.admin.sign_out(token, "local")
    except AuthError as error:
        current_app.logger.warning("Cierre de sesión no confirmado: %s", type(error).__name__)


def cerrar_por_caducidad():
    session.clear()
    flash(SESION_CADUCADA)
    return redirect(url_for("auth.login"))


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

    guardar_sesion(respuesta.session, int(time.time()))
    # Destino fijo: no se lee ningún parámetro, así no hay redirecciones a otras webs.
    return redirect(url_for("pacientes.listado"))


def _login_fallido(mensaje: str, correo: str, estado: int):
    return render_template("login.html", error=mensaje, correo=correo), estado


@bp.post("/logout")
def logout():
    if hay_sesion():
        revocar(session.pop(CLAVE_SESION))
        session.clear()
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
