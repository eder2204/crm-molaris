from datetime import UTC, datetime, timedelta

import pytest

from molaris import horas
from molaris.notas import marca_de_carga
from tests.test_pacientes import ID, LUCIA

NOTAS = "/rest/v1/notas"
PACIENTES = "/rest/v1/pacientes"
RUTA = f"/pacientes/{ID}/notas"
AHORA = datetime(2027, 7, 15, 10, tzinfo=UTC)


@pytest.fixture
def client(client, monkeypatch):
    monkeypatch.setattr(horas, "ahora", lambda: AHORA)
    return client.entrar()


@pytest.fixture
def marca(app, client):
    with app.app_context():
        return marca_de_carga()


def test_la_ficha_muestra_las_notas_escapadas_y_en_hora_de_madrid(client, supabase):
    nota = {"id": 1, "texto": "<b>Alergia</b>", "creado_en": "2027-07-15T08:30:00+00:00"}
    supabase.responde("GET", PACIENTES, [LUCIA])
    supabase.responde("GET", "/rest/v1/citas", [])
    supabase.responde("GET", NOTAS, [nota])
    html = client.get(f"/pacientes/{ID}").text
    assert "&lt;b&gt;Alergia&lt;/b&gt;" in html
    assert "Jueves, 15 de julio de 2027, 10:30" in html
    assert supabase.peticiones[1].url.params["paciente_id"] == f"eq.{ID}"


def test_guardar_nota(client, supabase, marca):
    supabase.responde("GET", NOTAS, [])
    supabase.responde("POST", NOTAS, [{}], estado=201)
    respuesta = client.enviar(RUTA, {"texto": " Revisión\r\nanual ", "marca": marca})
    assert respuesta.location == f"/pacientes/{ID}"
    assert supabase.cuerpo() == {"paciente_id": ID, "texto": "Revisión\nanual"}


def test_doble_envio_no_repite_la_nota_ni_da_error(client, supabase, marca):
    supabase.responde("GET", NOTAS, [{"texto": "Revisión"}])
    respuesta = client.enviar(RUTA, {"texto": "Revisión", "marca": marca})
    assert respuesta.location == f"/pacientes/{ID}"
    assert [p.method for p in supabase.peticiones] == ["GET"]
    parametros = supabase.peticiones[0].url.params
    desde = datetime.fromisoformat(parametros["creado_en"].removeprefix("gte."))
    assert desde == AHORA - timedelta(seconds=10)
    assert "Revisi" not in str(supabase.peticiones[0].url)


@pytest.mark.parametrize("marca", ["", "falsa"])
def test_marca_no_valida_no_da_error(client, supabase, marca):
    supabase.responde("GET", NOTAS, [])
    supabase.responde("POST", NOTAS, [{}], estado=201)
    assert client.enviar(RUTA, {"texto": "Revisión", "marca": marca}).status_code == 302


@pytest.mark.parametrize("texto", ["  ", "x" * 2001])
def test_nota_vacia_o_demasiado_larga(client, supabase, texto):
    supabase.responde("GET", PACIENTES, [LUCIA])
    supabase.responde("GET", "/rest/v1/citas", [])
    supabase.responde("GET", NOTAS, [])
    respuesta = client.enviar(RUTA, {"texto": texto})
    assert respuesta.status_code == 400
    assert "Escribe la nota, con un máximo de 2000 caracteres" in respuesta.text
    assert all(p.method == "GET" for p in supabase.peticiones)


def test_nota_sin_csrf_o_sin_sesion(app, client, supabase):
    assert client.post(RUTA, data={"texto": "x"}).location == "/pacientes"
    assert app.test_client().enviar(RUTA, {"texto": "x"}).location == "/login"
    assert supabase.peticiones == []


def test_con_la_ficha_abierta_horas_solo_mira_los_ultimos_5_minutos(
    client, supabase, marca, monkeypatch
):
    despues = AHORA + timedelta(hours=3)
    monkeypatch.setattr(horas, "ahora", lambda: despues)
    supabase.responde("GET", NOTAS, [])
    supabase.responde("POST", NOTAS, [{}], estado=201)
    client.enviar(RUTA, {"texto": "Revisión", "marca": marca})
    desde = supabase.peticiones[0].url.params["creado_en"].removeprefix("gte.")
    assert datetime.fromisoformat(desde) == despues - timedelta(minutes=5)
