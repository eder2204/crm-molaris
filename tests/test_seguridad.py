import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
PLANTILLAS = RAIZ / "molaris" / "templates"
PUBLICO = RAIZ / "public"


@pytest.mark.parametrize("ruta", ["/no-existe", "/envio.js"])
def test_cabeceras(client, ruta):
    cabeceras = client.get(ruta).headers
    csp = cabeceras["Content-Security-Policy"]
    assert "script-src 'self';" in csp
    assert "frame-ancestors 'none'" in csp
    assert "unsafe-inline" not in csp
    assert cabeceras["X-Content-Type-Options"] == "nosniff"
    assert cabeceras["X-Frame-Options"] == "DENY"
    assert cabeceras["Referrer-Policy"] == "same-origin"


def test_la_csp_permite_solo_los_recursos_de_la_hoja_de_estilos(client):
    csp = client.get("/envio.js").headers["Content-Security-Policy"]
    css = (PUBLICO / "estilo.css").read_text(encoding="utf-8")
    fuentes = re.findall(r'url\("(https:[^"]+/files/)[^"]+"\)', css)
    assert len(fuentes) == 2 == css.count("url(")
    permitidas = re.search(r"font-src ([^;]+)", csp)[1].split()
    assert permitidas == ["'self'", *fuentes]


def test_estilo_y_logo(client):
    html = client.get("/login").text
    for archivo in ("estilo.css", "favicon.svg"):
        assert f'href="/{archivo}"' in html
        assert client.get(f"/{archivo}").status_code == 200
    assert '<svg class="logo"' in html and ">Molaris</text>" in html


def test_plantillas_sin_codigo_en_linea():
    for plantilla in PLANTILLAS.rglob("*.html"):
        html = plantilla.read_text(encoding="utf-8")
        assert not re.search(r"<style|\sstyle=|\son\w+=|<script(?![^>]*\ssrc=)", html), plantilla
