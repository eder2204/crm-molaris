"""Pacientes."""

from flask import Blueprint, render_template

from .auth import exigir_sesion

bp = Blueprint("pacientes", __name__, url_prefix="/pacientes")
bp.before_request(exigir_sesion)


@bp.get("")
def listado():
    return render_template("pacientes/listado.html")
