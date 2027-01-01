from datetime import UTC, datetime

import pytest

from molaris import horas
from tests.test_pacientes import ID

CITAS = "/rest/v1/citas"
AHORA = datetime(2027, 7, 14, 22, 30, tzinfo=UTC)  # en Madrid ya es 15 de julio
CITA = {
    "id": 7,
    "inicio": "2027-07-15T08:00:00+00:00",
    "fin": "2027-07-15T08:30:00+00:00",
    "estado": "reservada",
    "paciente_id": ID,
    "pacientes": {"nombre": "Lucía Peña", "telefono": "600111222"},
    "servicios": {"nombre": "Limpieza"},
}


@pytest.fixture
def client(client, monkeypatch):
    monkeypatch.setattr(horas, "ahora", lambda: AHORA)
    return client.entrar()


def test_agenda_de_7_dias_desde_hoy(client, supabase):
    otra = {**CITA, "id": 8, "inicio": "2027-07-16T14:00:00+00:00"}
    supabase.responde("GET", CITAS, [CITA, otra])
    html = client.get("/citas").text
    assert supabase.peticiones[0].url.params.get_list("inicio") == [
        "gte.2027-07-14T22:00:00+00:00",
        "lt.2027-07-21T22:00:00+00:00",
    ]
    assert "Jueves, 15 de julio de 2027" in html and "Viernes, 16 de julio de 2027" in html
    assert "10:00–10:30" in html
    assert "Lucía Peña" in html and "Limpieza" in html


def test_agenda_desde_otro_dia(client, supabase):
    supabase.responde("GET", CITAS, [])
    html = client.get("/citas?desde=2027-01-11").text
    assert "No hay citas en estos días" in html
    desde = supabase.peticiones[0].url.params.get_list("inicio")[0]
    assert desde == "gte.2027-01-10T23:00:00+00:00"


def test_agenda_con_fecha_no_valida_muestra_hoy(client, supabase):
    supabase.responde("GET", CITAS, [])
    assert 'value="2027-07-15"' in client.get("/citas?desde=ayer").text


def test_la_agenda_exige_sesion(app):
    assert app.test_client().get("/citas").location == "/login"
