"""Pacientes: listado, búsqueda, ficha, alta, edición y baja."""

import re
from uuid import UUID

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from postgrest.exceptions import APIError

from .auth import exigir_sesion
from .errores import DUPLICADO
from .supa import db

bp = Blueprint("pacientes", __name__, url_prefix="/pacientes")
bp.before_request(exigir_sesion)

ESTADOS = ("lead", "activo", "inactivo")
POR_PAGINA = 25
COLUMNAS = "id,nombre,telefono,email,estado"
TELEFONO_REPETIDO = "Ya existe un paciente con ese teléfono."


def normalizar_telefono(texto: str) -> str:
    return re.sub(r"[\s().-]", "", texto)


def filtro_busqueda(texto: str) -> str:
    """Filtro `or` de PostgREST por nombre o teléfono, con el texto escapado."""

    def patron(valor: str) -> str:
        valor = valor.replace("*", "")  # PostgREST lo trata como comodín y no se puede escapar
        valor = re.sub(r"([\\%_])", r"\\\1", valor)  # comodines de LIKE
        valor = valor.replace("\\", "\\\\").replace('"', '\\"')  # comillas de PostgREST
        return f'"%{valor}%"'

    filtros = [f"nombre.ilike.{patron(texto)}"]
    telefono = normalizar_telefono(texto)
    if re.fullmatch(r"\+?\d+", telefono):
        filtros.append(f"telefono.ilike.{patron(telefono)}")
    return ",".join(filtros)


@bp.get("")
def listado():
    texto = request.args.get("q", "").strip()[:100]
    estado = request.args.get("estado", "")
    pagina = min(max(request.args.get("pagina", 1, type=int), 1), 10_000)

    consulta = db().table("pacientes").select(COLUMNAS)
    if texto:
        consulta = consulta.or_(filtro_busqueda(texto))
    if estado in ESTADOS:
        consulta = consulta.eq("estado", estado)
    inicio = (pagina - 1) * POR_PAGINA
    # Se pide una fila de más para saber si hay página siguiente.
    filas = consulta.order("nombre").order("id").range(inicio, inicio + POR_PAGINA).execute().data

    return render_template(
        "pacientes/listado.html",
        pacientes=filas[:POR_PAGINA],
        hay_mas=len(filas) > POR_PAGINA,
        pagina=pagina,
        q=texto,
        estado=estado,
        estados=ESTADOS,
    )


def buscar(paciente_id: UUID) -> dict:
    """Paciente con ese id, o un error 404."""
    respuesta = (
        db().table("pacientes").select(COLUMNAS).eq("id", str(paciente_id)).maybe_single().execute()
    )
    if respuesta is None:
        abort(404)
    return respuesta.data


def leer_formulario() -> tuple[dict, dict]:
    """Datos del paciente ya normalizados y errores por campo."""
    datos = {
        "nombre": " ".join(request.form.get("nombre", "").split()),
        "telefono": normalizar_telefono(request.form.get("telefono", "")),
        "email": request.form.get("email", "").strip() or None,
        "estado": request.form.get("estado", ""),
    }
    errores = {}
    if not 1 <= len(datos["nombre"]) <= 120:
        errores["nombre"] = "Escribe el nombre, con un máximo de 120 caracteres."
    if not re.fullmatch(r"\+?[0-9]{9,15}", datos["telefono"]):
        errores["telefono"] = "Escribe un teléfono válido, de 9 a 15 cifras."
    if datos["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", datos["email"]):
        errores["email"] = "El correo electrónico no es válido."
    if datos["estado"] not in ESTADOS:
        errores["estado"] = "Elige un estado de la lista."
    return datos, errores


def formulario_edicion(paciente_id: UUID, datos: dict, errores=None, estado=200):
    return render_template(
        "pacientes/formulario.html",
        titulo="Editar paciente",
        accion=url_for("pacientes.editar", paciente_id=paciente_id),
        volver=url_for("pacientes.ficha", paciente_id=paciente_id),
        p=datos,
        errores=errores or {},
        estados=ESTADOS,
    ), estado


@bp.get("/<uuid:paciente_id>")
def ficha(paciente_id):
    return render_template("pacientes/ficha.html", p=buscar(paciente_id))


@bp.route("/<uuid:paciente_id>/editar", methods=["GET", "POST"])
def editar(paciente_id):
    if request.method == "GET":
        return formulario_edicion(paciente_id, buscar(paciente_id))

    datos, errores = leer_formulario()
    if errores:
        return formulario_edicion(paciente_id, datos, errores, 400)
    try:
        filas = db().table("pacientes").update(datos).eq("id", str(paciente_id)).execute().data
    except APIError as error:
        if error.code != DUPLICADO:
            raise
        return formulario_edicion(paciente_id, datos, {"telefono": TELEFONO_REPETIDO}, 409)
    if not filas:
        abort(404)
    flash("Cambios guardados.")
    return redirect(url_for("pacientes.ficha", paciente_id=paciente_id))
