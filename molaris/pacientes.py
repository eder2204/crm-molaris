"""Pacientes: listado y búsqueda."""

import re

from flask import Blueprint, render_template, request

from .auth import exigir_sesion
from .supa import db

bp = Blueprint("pacientes", __name__, url_prefix="/pacientes")
bp.before_request(exigir_sesion)

ESTADOS = ("lead", "activo", "inactivo")
POR_PAGINA = 25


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

    consulta = db().table("pacientes").select("id,nombre,telefono,email,estado")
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
