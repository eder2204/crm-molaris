"""Errores de Supabase convertidos en mensajes claros."""

from flask import Flask, render_template

SIN_CONEXION = "No se ha podido conectar con el servicio. Inténtalo de nuevo en unos minutos."


class ServicioNoDisponible(Exception):
    """Fallo temporal de Supabase o de la red. La sesión del usuario se conserva."""


def registrar_errores(app: Flask) -> None:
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
