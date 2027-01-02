"""Cabeceras de seguridad de todas las respuestas."""

from flask import Flask, Response, session

CSP = "; ".join(
    (
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' https://cdn.jsdelivr.net/npm/@picocss/pico@2.1.1/css/pico.min.css",
        "font-src 'self' https://cdn.jsdelivr.net/npm/@fontsource-variable/lora@6.0.3/files/"
        " https://cdn.jsdelivr.net/npm/@fontsource-variable/figtree@6.0.1/files/",
        "img-src 'self' data:",  # Pico incluye sus iconos como data:
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    )
)


def registrar_cabeceras(app: Flask) -> None:
    @app.after_request
    def cabeceras(respuesta: Response) -> Response:
        respuesta.headers["Content-Security-Policy"] = CSP
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["X-Frame-Options"] = "DENY"
        # Con no-referrer, Flask-WTF rechazaría los formularios en HTTPS.
        respuesta.headers["Referrer-Policy"] = "same-origin"
        if session:  # puede haber datos de pacientes
            respuesta.headers["Cache-Control"] = "no-store"
        return respuesta
