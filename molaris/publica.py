"""Página pública de la clínica. No usa la sesión ni llama a Supabase."""

from flask import Blueprint, render_template

bp = Blueprint("publica", __name__)

# Coinciden con la tabla servicios: si cambian allí, hay que actualizarlos aquí.
TRATAMIENTOS = (
    {
        "id": "revision",
        "nombre": "Revisión y diagnóstico",
        "corto": "Revisión dental",
        "minutos": 30,
        "precio": "Gratuita",
        "foto": "inicio-revision.webp",
        "alt": "Un dentista con mascarilla examina la boca de una paciente con un espejo dental.",
        "texto": "Es siempre la primera visita. Se examina la boca y se explica qué hacer.",
    },
    {
        "id": "limpieza",
        "nombre": "Limpieza dental",
        "corto": "Limpieza dental",
        "minutos": 45,
        "precio": "50 €",
        "foto": "inicio-limpieza.webp",
        "alt": "Una paciente recostada, con los ojos cerrados, durante una limpieza dental.",
        "texto": "Retira la placa y el sarro que el cepillado no elimina.",
    },
    {
        "id": "empaste",
        "nombre": "Empaste",
        "corto": "Empastes",
        "minutos": 45,
        "precio": "60 €",
        "foto": "inicio-empaste.webp",
        "alt": "Primer plano de una boca abierta mientras se revisa una muela con un espejo.",
        "texto": "Repara un diente con caries y recupera su forma.",
    },
    {
        "id": "blanqueamiento",
        "nombre": "Blanqueamiento",
        "corto": "Blanqueamiento",
        "minutos": 60,
        "precio": "200 €",
        "foto": "inicio-blanqueamiento.webp",
        "alt": "Primer plano de una sonrisa con los dientes blancos.",
        "texto": "Aclara el tono de los dientes. Antes se comprueba en la revisión si es adecuado.",
    },
)


@bp.get("/")
def inicio():
    return render_template("publica/inicio.html", tratamientos=TRATAMIENTOS)
