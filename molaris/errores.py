"""Errores de Supabase convertidos en mensajes claros."""

import httpx
from flask import Flask, current_app, render_template
from postgrest.exceptions import APIError

SIN_CONEXION = "No se ha podido conectar con el servicio. Inténtalo de nuevo en unos minutos."

# El nombre de la restricción es más preciso que el código, así que se mira primero.
POR_RESTRICCION = {
    "citas_sin_solape": "Ese hueco ya está ocupado. Elige otra hora.",
    "citas_en_horario": (
        "La cita debe empezar y terminar dentro del horario: de lunes a viernes, "
        "de 9:00 a 14:00 o de 16:00 a 20:00."
    ),
}
POR_CODIGO = {
    "23P01": POR_RESTRICCION["citas_sin_solape"],
    "23503": "El paciente o el servicio ya no existe.",
    "42501": "No tienes permiso para esta operación.",
}
DUPLICADO = "23505"
SOLAPE = "23P01"
TOKEN_RECHAZADO = {"PGRST301", "PGRST302", "PGRST303"}


class ServicioNoDisponible(Exception):
    """Fallo temporal de Supabase o de la red. La sesión del usuario se conserva."""


def traducir(error: APIError) -> str | None:
    """Mensaje para el usuario, o None si el error no es de los esperados."""
    for restriccion, mensaje in POR_RESTRICCION.items():
        if restriccion in (error.message or ""):
            return mensaje
    return POR_CODIGO.get(error.code)


def registrar_errores(app: Flask) -> None:
    from .auth import cerrar_por_caducidad  # aquí para evitar una importación circular

    @app.errorhandler(404)
    def no_encontrado(_error):
        return render_template("error.html", mensaje="No hemos encontrado esa página."), 404

    @app.errorhandler(500)
    def error_interno(_error):
        mensaje = "Ha ocurrido un error inesperado. Inténtalo de nuevo."
        return render_template("error.html", mensaje=mensaje), 500

    @app.errorhandler(ServicioNoDisponible)
    def sin_servicio(_error):
        return render_template("error.html", mensaje=SIN_CONEXION), 503

    @app.errorhandler(httpx.RequestError)
    def sin_red(error):
        current_app.logger.error("Fallo de red con Supabase: %s", type(error).__name__)
        return render_template("error.html", mensaje=SIN_CONEXION), 503

    @app.errorhandler(APIError)
    def error_de_datos(error):
        # Solo el código: el mensaje y los detalles pueden incluir datos personales.
        current_app.logger.error("Error de Supabase con código %s", error.code)
        if error.code in TOKEN_RECHAZADO:
            return cerrar_por_caducidad()
        mensaje = traducir(error)
        if mensaje:
            return render_template("error.html", mensaje=mensaje), 400
        mensaje = "No se ha podido completar la operación. Inténtalo de nuevo."
        return render_template("error.html", mensaje=mensaje), 502
