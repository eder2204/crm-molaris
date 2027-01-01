from datetime import UTC, datetime

import pytest

from molaris import horas
from tests.test_pacientes import ID, LUCIA

CITAS = "/rest/v1/citas"
PACIENTES = "/rest/v1/pacientes"
SERVICIOS = "/rest/v1/servicios"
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


LIMPIEZA = {"id": 3, "nombre": "Limpieza", "minutos": 45}
RESERVA = {"paciente": ID, "servicio": "3", "inicio": "2027-07-15T10:00"}
SOLAPE = {"code": "23P01", "message": 'violates exclusion constraint "citas_sin_solape"'}
HORARIO = {"code": "23514", "message": 'violates check constraint "citas_en_horario"'}


@pytest.fixture
def con_paciente(supabase):
    supabase.responde("GET", PACIENTES, [LUCIA])
    supabase.responde("GET", SERVICIOS, [LIMPIEZA])


def test_formulario_de_reserva(client, con_paciente):
    html = client.get(f"/citas/nueva?paciente={ID}").text
    assert "Reservar cita para Lucía Peña" in html and "Limpieza (45 min)" in html


@pytest.mark.parametrize(
    ("inicio", "inicio_utc", "fin_utc"),
    [
        ("2027-07-15T10:00", "2027-07-15T08:00:00+00:00", "2027-07-15T08:45:00+00:00"),
        ("2028-01-14T10:00", "2028-01-14T09:00:00+00:00", "2028-01-14T09:45:00+00:00"),
    ],
)
def test_reserva_en_verano_y_en_invierno(
    client, supabase, con_paciente, inicio, inicio_utc, fin_utc
):
    supabase.responde("POST", CITAS, [CITA], estado=201)
    # Los minutos enviados por el navegador se ignoran
    respuesta = client.enviar("/citas/nueva", {**RESERVA, "inicio": inicio, "minutos": "5"})
    assert respuesta.location == f"/citas?desde={inicio[:10]}"
    assert supabase.cuerpo() == {
        "paciente_id": ID,
        "servicio_id": 3,
        "inicio": inicio_utc,
        "fin": fin_utc,
        "estado": "reservada",
    }


def test_reserva_fuera_de_horario_conserva_lo_escrito(client, supabase, con_paciente):
    supabase.responde("POST", CITAS, HORARIO, estado=400)
    respuesta = client.enviar("/citas/nueva", {**RESERVA, "inicio": "2027-07-15T13:30"})
    assert respuesta.status_code == 409
    assert "La cita debe empezar y terminar dentro del horario" in respuesta.text
    assert 'value="2027-07-15T13:30"' in respuesta.text
    assert '<option value="3" selected>' in respuesta.text


@pytest.mark.parametrize(
    ("campo", "valor", "mensaje"),
    [
        ("servicio", "99", "Elige un servicio"),
        ("inicio", "mañana", "fecha y una hora válidas"),
        ("inicio", "2027-07-15T00:30", "fecha y una hora futuras"),
    ],
)
def test_reserva_no_valida(client, supabase, con_paciente, campo, valor, mensaje):
    respuesta = client.enviar("/citas/nueva", {**RESERVA, campo: valor})
    assert respuesta.status_code == 400
    assert mensaje in respuesta.text
    assert all(p.method == "GET" for p in supabase.peticiones)


def test_no_se_reserva_para_un_paciente_inactivo(client, supabase):
    supabase.responde("GET", PACIENTES, [{**LUCIA, "estado": "inactivo"}])
    assert client.enviar("/citas/nueva", RESERVA).location == f"/pacientes/{ID}"


def test_reserva_sin_paciente(client):
    assert client.get("/citas/nueva").location == "/pacientes"
    assert client.get("/citas/nueva?paciente=otro").location == "/pacientes"


def test_reserva_sin_csrf(client, supabase):
    assert client.post("/citas/nueva", data=RESERVA).status_code == 302
    assert supabase.peticiones == []


def test_hueco_ocupado_por_otra_cita(client, supabase, con_paciente):
    supabase.responde("POST", CITAS, SOLAPE, estado=409)
    supabase.responde("GET", CITAS, [])
    respuesta = client.enviar("/citas/nueva", RESERVA)
    assert respuesta.status_code == 409
    assert "Ese hueco ya está ocupado" in respuesta.text


def test_doble_envio_de_la_reserva_no_da_error(client, supabase, con_paciente):
    supabase.responde("POST", CITAS, SOLAPE, estado=409)
    supabase.responde("GET", CITAS, [{"id": 7}])
    respuesta = client.enviar("/citas/nueva", RESERVA)
    assert respuesta.location == "/citas?desde=2027-07-15"
    parametros = supabase.peticiones[-1].url.params
    assert parametros["paciente_id"] == f"eq.{ID}"
    assert parametros["servicio_id"] == "eq.3"
    assert parametros["inicio"] == "eq.2027-07-15T08:00:00+00:00"
    assert parametros["estado"] == "eq.reservada"


def test_cancelar_pide_confirmacion_sin_modificar(client, supabase):
    supabase.responde("GET", CITAS, [CITA])
    html = client.get("/citas/7/cancelar").text
    assert "Sí, cancelar la cita" in html and "de 10:00 a 10:30" in html
    assert [p.method for p in supabase.peticiones] == ["GET"]


def test_cancelar(client, supabase):
    supabase.responde("GET", CITAS, [CITA])
    supabase.responde("PATCH", CITAS, [CITA])
    assert client.enviar("/citas/7/cancelar").location == "/citas?desde=2027-07-15"
    assert supabase.cuerpo() == {"estado": "cancelada"}
    assert supabase.peticiones[-1].url.params["id"] == "eq.7"


def test_cancelar_dos_veces_no_da_error(client, supabase):
    supabase.responde("GET", CITAS, [{**CITA, "estado": "cancelada"}])
    assert client.enviar("/citas/7/cancelar").location == "/citas?desde=2027-07-15"
    assert [p.method for p in supabase.peticiones] == ["GET"]


def test_cancelar_una_cita_inexistente(client, supabase):
    supabase.responde("GET", CITAS, [])
    assert client.enviar("/citas/7/cancelar").status_code == 404
    assert client.get(f"/citas/{10**30}/cancelar").status_code == 404


def test_cancelar_sin_csrf(client, supabase):
    assert client.post("/citas/7/cancelar").location == "/citas/7/cancelar"
    assert supabase.peticiones == []


def test_la_ficha_muestra_las_citas(client, supabase):
    supabase.responde("GET", PACIENTES, [LUCIA])
    supabase.responde("GET", "/rest/v1/notas", [])
    supabase.responde("GET", CITAS, [CITA, {**CITA, "id": 8, "estado": "cancelada"}])
    html = client.get(f"/pacientes/{ID}").text
    assert "Jueves, 15 de julio de 2027" in html and "10:00–10:30" in html
    assert "/citas/7/cancelar" in html and "/citas/8/cancelar" not in html


def test_la_baja_avisa_de_las_citas_pendientes(client, supabase):
    supabase.responde("GET", PACIENTES, [LUCIA])
    supabase.responde("GET", CITAS, [CITA])
    html = client.get(f"/pacientes/{ID}/baja").text
    assert "Tiene citas pendientes" in html and "/citas/7/cancelar" in html
    parametros = supabase.peticiones[-1].url.params
    assert parametros["estado"] == "eq.reservada"
    assert parametros["inicio"] == f"gte.{AHORA.isoformat()}"


def test_cancelar_sin_efecto_no_dice_que_se_ha_cancelado(client, supabase):
    supabase.responde("GET", CITAS, [CITA])
    supabase.responde("PATCH", CITAS, [])
    supabase.responde("GET", CITAS, [CITA])
    respuesta = client.enviar("/citas/7/cancelar", follow_redirects=True)
    assert "No se ha podido cancelar la cita" in respuesta.text
    assert "Cita cancelada." not in respuesta.text
