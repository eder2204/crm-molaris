"""Pacientes: listado, búsqueda, ficha, alta, edición y baja."""

import re
from uuid import UUID, uuid4

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from postgrest.exceptions import APIError

from . import horas
from .auth import exigir_sesion
from .errores import DUPLICADO
from .notas import marca_de_carga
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


def formulario_edicion(paciente_id: UUID, datos: dict, errores=None, estado=200, aviso=None):
    return render_template(
        "pacientes/formulario.html",
        titulo="Editar paciente",
        accion=url_for("pacientes.editar", paciente_id=paciente_id),
        volver=url_for("pacientes.ficha", paciente_id=paciente_id),
        p=datos,
        errores=errores or {},
        estados=ESTADOS,
        aviso_general=aviso,
    ), estado


def formulario_alta(nuevo_id: UUID, datos: dict, errores=None, estado=200):
    return render_template(
        "pacientes/formulario.html",
        titulo="Nuevo paciente",
        accion=url_for("pacientes.nuevo"),
        volver=url_for("pacientes.listado"),
        nuevo_id=nuevo_id,
        p=datos,
        errores=errores or {},
        estados=ESTADOS,
    ), estado


@bp.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    if request.method == "GET":
        return formulario_alta(uuid4(), {"estado": "lead"})

    # El id viaja en el formulario: un segundo envío choca con el primero y no crea otro paciente.
    nuevo_id = request.form.get("id", type=UUID) or uuid4()
    datos, errores = leer_formulario()
    if errores:
        return formulario_alta(nuevo_id, datos, errores, 400)
    try:
        db().table("pacientes").insert({"id": str(nuevo_id), **datos}).execute()
    except APIError as error:
        if error.code != DUPLICADO:
            raise
        creado = (
            db().table("pacientes").select(COLUMNAS).eq("id", str(nuevo_id)).maybe_single()
        ).execute()
        if creado is None:
            return formulario_alta(nuevo_id, datos, {"telefono": TELEFONO_REPETIDO}, 409)
        if any(creado.data[campo] != valor for campo, valor in datos.items()):
            aviso = "Este paciente ya estaba creado. Revisa los datos y guarda los cambios."
            return formulario_edicion(nuevo_id, datos, aviso=aviso)
    flash("Paciente creado.")
    return redirect(url_for("pacientes.ficha", paciente_id=nuevo_id))


def mostrar_ficha(paciente_id: UUID, nota: str = "", error_nota: str | None = None) -> str:
    paciente = buscar(paciente_id)
    notas = (
        db()
        .table("notas")
        .select("id,texto,creado_en")
        .eq("paciente_id", str(paciente_id))
        .order("creado_en", desc=True)
        .execute()
        .data
    )
    citas = (
        db()
        .table("citas")
        .select("id,inicio,fin,estado,servicios(nombre)")
        .eq("paciente_id", str(paciente_id))
        .order("inicio", desc=True)
        .execute()
        .data
    )
    return render_template(
        "pacientes/ficha.html",
        p=paciente,
        citas=citas,
        notas=notas,
        nota=nota,
        error_nota=error_nota,
        marca=marca_de_carga(),
    )


@bp.get("/<uuid:paciente_id>")
def ficha(paciente_id):
    return mostrar_ficha(paciente_id)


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


@bp.route("/<uuid:paciente_id>/baja", methods=["GET", "POST"])
def baja(paciente_id):
    """La baja es un cambio de estado: se conservan las notas y las citas."""
    if request.method == "GET":
        paciente = buscar(paciente_id)
        futuras = (
            db()
            .table("citas")
            .select("id,inicio,servicios(nombre)")
            .eq("paciente_id", str(paciente_id))
            .eq("estado", "reservada")
            .gte("inicio", horas.ahora().isoformat())
            .order("inicio")
            .execute()
            .data
        )
        return render_template("pacientes/baja.html", p=paciente, futuras=futuras)

    cambio = {"estado": "inactivo"}
    if not db().table("pacientes").update(cambio).eq("id", str(paciente_id)).execute().data:
        abort(404)
    flash("Paciente dado de baja.")
    return redirect(url_for("pacientes.ficha", paciente_id=paciente_id))
