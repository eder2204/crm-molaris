import re
from pathlib import Path

import pytest

PLANTILLAS = Path(__file__).resolve().parent.parent / "molaris" / "templates"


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


def test_plantillas_sin_codigo_en_linea():
    for plantilla in PLANTILLAS.rglob("*.html"):
        html = plantilla.read_text(encoding="utf-8")
        assert not re.search(r"<style|\sstyle=|\son\w+=|<script(?![^>]*\ssrc=)", html), plantilla
