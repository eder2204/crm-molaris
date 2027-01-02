"""Comprobación de que la aplicación responde. No usa la sesión ni llama a Supabase."""

from flask import Blueprint

bp = Blueprint("salud", __name__)


@bp.get("/salud")
def salud():
    return {"estado": "ok"}
