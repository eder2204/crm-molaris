"""Notas de un paciente. Se leen en su ficha."""

from datetime import datetime, timedelta

from flask import Blueprint, current_app, flash, redirect, request, url_for
from itsdangerous import BadSignature, URLSafeSerializer

from . import horas
from .auth import exigir_sesion
from .supa import db

bp = Blueprint("notas", __name__, url_prefix="/pacientes/<uuid:paciente_id>/notas")
bp.before_request(exigir_sesion)

MAXIMO = 2000
# El reloj de la web y el de la base de datos pueden diferir unos segundos.
MARGEN = timedelta(seconds=10)
# Pasado este tiempo, una nota idéntica se considera nueva y no un doble envío.
VENTANA = timedelta(minutes=5)


def _firmador() -> URLSafeSerializer:
    return URLSafeSerializer(current_app.secret_key, salt="formulario-nota")


def marca_de_carga() -> str:
    """Hora firmada en la que se muestra el formulario."""
    return _firmador().dumps(horas.ahora().isoformat())


def _leer_marca(texto: str) -> datetime:
    try:
        return datetime.fromisoformat(_firmador().loads(texto))
    except (BadSignature, TypeError, ValueError):
        return horas.ahora()


def _ya_guardada(paciente_id: str, texto: str, desde: datetime) -> bool:
    """Indica si este mismo formulario ya guardó la nota.

    Se compara aquí y no en la consulta, para que el texto de la nota no viaje en la URL.
    """
    desde = max(desde - MARGEN, horas.ahora() - VENTANA)
    recientes = (
        db()
        .table("notas")
        .select("texto")
        .eq("paciente_id", paciente_id)
        .gte("creado_en", desde.isoformat())
        .execute()
        .data
    )
    return any(nota["texto"] == texto for nota in recientes)


@bp.post("")
def crear(paciente_id):
    from .pacientes import mostrar_ficha  # aquí para evitar una importación circular

    texto = request.form.get("texto", "").replace("\r\n", "\n").strip()
    if not 1 <= len(texto) <= MAXIMO:
        error = f"Escribe la nota, con un máximo de {MAXIMO} caracteres."
        return mostrar_ficha(paciente_id, nota=texto, error_nota=error), 400

    if not _ya_guardada(str(paciente_id), texto, _leer_marca(request.form.get("marca", ""))):
        db().table("notas").insert({"paciente_id": str(paciente_id), "texto": texto}).execute()
    flash("Nota guardada.")
    return redirect(url_for("pacientes.ficha", paciente_id=paciente_id))
