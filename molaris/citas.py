"""Citas: agenda, reserva y cancelación."""

from datetime import timedelta
from itertools import groupby
from uuid import UUID

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from postgrest.exceptions import APIError

from . import horas
from .auth import exigir_sesion
from .errores import SOLAPE, traducir
from .pacientes import buscar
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


def _agenda_del(inicio) -> str:
    return url_for("citas.agenda", desde=horas.en_madrid(inicio).date().isoformat())


def _ya_reservada(cita: dict) -> bool:
    return bool(db().table("citas").select("id").match(cita).limit(1).execute().data)


@bp.route("/nueva", methods=["GET", "POST"])
def nueva():
    paciente_id = request.values.get("paciente", type=UUID)
    if paciente_id is None:
        flash("Elige un paciente y pulsa «Reservar cita» en su ficha.")
        return redirect(url_for("pacientes.listado"))
    paciente = buscar(paciente_id)
    if paciente["estado"] == "inactivo":
        flash("Este paciente está inactivo. Reactívalo desde «Editar» para reservar una cita.")
        return redirect(url_for("pacientes.ficha", paciente_id=paciente_id))

    servicios = db().table("servicios").select("id,nombre,minutos").order("nombre").execute().data

    def formulario(error=None, estado=200):
        return render_template(
            "citas/nueva.html",
            p=paciente,
            servicios=servicios,
            servicio=request.form.get("servicio", ""),
            inicio=request.form.get("inicio", ""),
            error=error,
        ), estado

    if request.method == "GET":
        return formulario()

    elegido = request.form.get("servicio", "")
    servicio = next((s for s in servicios if str(s["id"]) == elegido), None)
    inicio = horas.leer_inicio(request.form.get("inicio", ""))
    if servicio is None:
        return formulario("Elige un servicio de la lista.", 400)
    if inicio is None:
        return formulario("Escribe una fecha y una hora válidas.", 400)
    if inicio <= horas.ahora():
        return formulario("Elige una fecha y una hora futuras.", 400)

    cita = {
        "paciente_id": str(paciente_id),
        "servicio_id": servicio["id"],
        "inicio": inicio.isoformat(),
        "estado": "reservada",
    }
    fin = horas.calcular_fin(inicio, servicio["minutos"])
    try:
        db().table("citas").insert({**cita, "fin": fin.isoformat()}).execute()
    except APIError as error:
        mensaje = traducir(error)
        if mensaje is None:
            raise
        # Un doble envío choca con la cita que acaba de crear el primero: no es un error.
        if error.code != SOLAPE or not _ya_reservada(cita):
            return formulario(mensaje, 409)
    flash("Cita reservada.")
    return redirect(_agenda_del(inicio))


def _buscar_cita(cita_id: int) -> dict:
    respuesta = db().table("citas").select(COLUMNAS).eq("id", cita_id).maybe_single().execute()
    if respuesta is None:
        abort(404)
    return respuesta.data


# El máximo es el de un bigint: un número mayor daría un error en la base de datos.
@bp.route("/<int(max=9223372036854775807):cita_id>/cancelar", methods=["GET", "POST"])
def cancelar(cita_id):
    cita = _buscar_cita(cita_id)
    if cita["estado"] == "reservada":
        if request.method == "GET":
            return render_template("citas/cancelar.html", c=cita)
        cambio = {"estado": "cancelada"}
        if not db().table("citas").update(cambio).eq("id", cita_id).execute().data:
            flash("No se ha podido cancelar la cita. Inténtalo de nuevo.")
            return redirect(_agenda_del(cita["inicio"]))
    flash("Cita cancelada.")
    return redirect(_agenda_del(cita["inicio"]))
