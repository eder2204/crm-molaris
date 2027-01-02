"""Página pública de la clínica. No usa la sesión ni llama a Supabase."""

from flask import Blueprint, render_template

bp = Blueprint("publica", __name__)

TRATAMIENTOS = (
    {
        "nombre": "Revisión y diagnóstico",
        "minutos": 30,
        "precio": "Gratuita",
        "foto": "revision.webp",
        "alto": 448,
        "ancho": 538,
        "alt": "Un dentista con mascarilla examina la boca de una paciente con un espejo dental.",
    },
    {
        "nombre": "Limpieza dental",
        "minutos": 45,
        "precio": "50 €",
        "foto": "limpieza.webp",
        "alto": 446,
        "ancho": 536,
        "alt": "Una paciente recostada, con los ojos cerrados, durante una limpieza dental.",
    },
    {
        "nombre": "Empaste",
        "minutos": 45,
        "precio": "60 €",
        "foto": "empaste.webp",
        "alto": 446,
        "ancho": 536,
        "alt": "Primer plano de una boca abierta mientras se revisa una muela con un espejo.",
    },
    {
        "nombre": "Blanqueamiento",
        "minutos": 60,
        "precio": "200 €",
        "foto": "blanqueamiento.webp",
        "alto": 446,
        "ancho": 536,
        "alt": "Primer plano de una sonrisa con los dientes blancos.",
    },
)


@bp.get("/")
def inicio():
    return render_template("publica/inicio.html", tratamientos=TRATAMIENTOS)
