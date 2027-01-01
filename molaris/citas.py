"""Citas: agenda, reserva y cancelación."""

from datetime import timedelta
from itertools import groupby

from flask import Blueprint, render_template, request

from . import horas
from .auth import exigir_sesion
from .supa import db

bp = Blueprint("citas", __name__, url_prefix="/citas")
bp.before_request(exigir_sesion)

DIAS_AGENDA = 7
COLUMNAS = "id,inicio,fin,estado,paciente_id,pacientes(nombre,telefono),servicios(nombre)"


@bp.get("")
def agenda():
    hoy = horas.en_madrid(horas.ahora()).date()
    desde = horas.leer_dia(request.args.get("desde", "")) or hoy
    hasta = desde + timedelta(days=DIAS_AGENDA)
    citas = (
        db()
        .table("citas")
        .select(COLUMNAS)
        .gte("inicio", horas.inicio_del_dia(desde).isoformat())
        .lt("inicio", horas.inicio_del_dia(hasta).isoformat())
        .order("inicio")
        .execute()
        .data
    )
    dias = groupby(citas, key=lambda cita: horas.en_madrid(cita["inicio"]).date())
    return render_template(
        "citas/agenda.html",
        dias=[(dia, list(del_dia)) for dia, del_dia in dias],
        desde=desde,
        ultimo=hasta - timedelta(days=1),
        anterior=desde - timedelta(days=DIAS_AGENDA),
        siguiente=hasta,
    )
