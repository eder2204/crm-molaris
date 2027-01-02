import re
from pathlib import Path

import pytest

from molaris.publica import TRATAMIENTOS

PUBLICO = Path(__file__).resolve().parent.parent / "public"


@pytest.fixture(params=["sin sesión", "con sesión", "sesión caducada"])
def visitante(request, client):
    """La página pública es igual para todos."""
    if request.param == "con sesión":
        client.entrar()
    elif request.param == "sesión caducada":
        client.entrar(caduca_en=-10, hace=9 * 60 * 60)
    return client


def test_la_raiz_es_publica_y_no_llama_a_supabase(visitante, supabase):
    respuesta = visitante.get("/")
    assert respuesta.status_code == 200
    assert "Una sonrisa sana comienza aquí" in respuesta.text
    assert "Set-Cookie" not in respuesta.headers
    assert supabase.peticiones == []


def test_no_muestra_nada_del_panel(client):
    html = client.entrar().get("/").text
    assert "/logout" not in html and "/pacientes" not in html
    assert 'method="post"' not in html and "csrf_token" not in html


def test_no_consume_los_avisos_del_panel(client):
    with client.session_transaction() as sesion:
        sesion["_flashes"] = [("message", "Aviso del panel")]
    assert "Aviso del panel" not in client.get("/").text
    assert "Aviso del panel" in client.get("/login").text


def test_los_enlaces_internos_existen(client):
    html = client.get("/").text
    destinos = set(re.findall(r'href="#([^"]+)"', html))
    secciones = {"contenido", "inicio", "tratamientos", "nosotros", "contacto"}
    assert destinos == secciones | {"revision", "limpieza", "empaste", "blanqueamiento"}
    assert destinos <= set(re.findall(r'id="([^"]+)"', html))
    assert len(re.findall(r'href="#contacto">.*Solicitar cita', html)) == 2


@pytest.mark.parametrize(
    ("nombre", "duracion", "precio"),
    [
        ("Revisión y diagnóstico", "30 min", "Gratuita"),
        ("Limpieza dental", "45 min", "50 €"),
        ("Empaste", "45 min", "60 €"),
        ("Blanqueamiento", "60 min", "200 €"),
    ],
)
def test_tratamientos(client, nombre, duracion, precio):
    ficha = client.get("/").text.split(f"<h3>{nombre}</h3>")[1].split("</li>")[0]
    assert duracion in ficha and precio in ficha


def test_fotos_con_texto_alternativo_y_carga_diferida(client):
    fotos = re.findall(r"<img[^>]+>", client.get("/").text)
    assert len(fotos) == 7
    for foto in fotos:
        ruta = re.search(r'src="([^"]+)"', foto)[1]
        assert (PUBLICO / ruta.lstrip("/")).is_file()
        assert client.get(ruta).mimetype == "image/webp"
        decorativa = "planta" in ruta
        assert (len(re.search(r'alt="([^"]*)"', foto)[1]) > 20) != decorativa
        assert ('loading="lazy"' in foto) == ("portada" not in ruta and not decorativa)


def test_contacto_y_pie(client):
    html = client.get("/").text
    assert 'href="mailto:citas@molaris.example"' in html
    assert "9:00 a 14:00" in html and "16:00 a 20:00" in html
    assert "Clínica ficticia creada para una práctica. Imágenes generadas con IA." in html
    assert '<a href="/login">Acceso del personal</a>' in html


def test_el_logo_del_panel_lleva_a_pacientes(client, supabase):
    assert '<a href="/"><svg' in client.get("/no-existe").text
    assert '<a href="/pacientes"><svg' in client.entrar().get("/no-existe").text


def test_asistente(client):
    html = client.get("/").text
    assert 'id="asistente"' in html and "Respuestas automáticas" in html
    codigo = client.get("/asistente.js").text
    assert "textContent" in codigo and ".innerHTML" not in codigo


def test_el_asistente_da_los_mismos_precios_que_la_pagina(client):
    codigo = client.get("/asistente.js").text
    for t in TRATAMIENTOS:
        assert f"({t['minutos']} min, {t['precio'].lower()})" in codigo, t["nombre"]


def test_la_pagina_publica_no_carga_nada_externo(client):
    html = client.get("/").text
    css = (PUBLICO / "inicio.css").read_text(encoding="utf-8")
    assert "https://" not in html and "https://" not in css
    for fuente in re.findall(r'url\("([^"]+)"\)', css):
        assert client.get(fuente).status_code == 200
