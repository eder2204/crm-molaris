import pytest

from molaris.pacientes import filtro_busqueda

TABLA = "/rest/v1/pacientes"
ID = "11111111-1111-4111-8111-111111111111"
LUCIA = {
    "id": ID,
    "nombre": "Lucía Peña",
    "telefono": "600111222",
    "email": None,
    "estado": "lead",
}


@pytest.fixture
def client(client):
    return client.entrar()


def test_listado(client, supabase):
    supabase.responde("GET", TABLA, [LUCIA])
    respuesta = client.get("/pacientes")
    assert "Lucía Peña" in respuesta.text
    assert supabase.peticiones[0].headers["Authorization"] == "Bearer token-a"
    assert "Siguiente" not in respuesta.text


def test_listado_vacio(client, supabase):
    supabase.responde("GET", TABLA, [])
    assert "No hay pacientes que mostrar" in client.get("/pacientes").text


def test_busca_por_texto_y_estado(client, supabase):
    supabase.responde("GET", TABLA, [LUCIA])
    client.get("/pacientes", query_string={"q": "600 111", "estado": "lead"})
    parametros = supabase.peticiones[0].url.params
    assert parametros["or"] == '(nombre.ilike."%600 111%",telefono.ilike."%600111%")'
    assert parametros["estado"] == "eq.lead"


def test_estado_desconocido_se_ignora(client, supabase):
    supabase.responde("GET", TABLA, [])
    client.get("/pacientes?estado=otro")
    assert "estado" not in supabase.peticiones[0].url.params


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("a,estado.eq.activo", 'nombre.ilike."%a,estado.eq.activo%"'),
        ("O)(", 'nombre.ilike."%O)(%"'),
        ('a"b', 'nombre.ilike."%a\\"b%"'),
        ("50%_*", 'nombre.ilike."%50\\\\%\\\\_%"'),
    ],
)
def test_la_busqueda_escapa_caracteres_especiales(texto, esperado):
    assert filtro_busqueda(texto) == esperado


def test_paginacion(client, supabase):
    supabase.responde("GET", TABLA, [LUCIA] * 26)
    respuesta = client.get("/pacientes?pagina=2")
    parametros = supabase.peticiones[0].url.params
    assert (parametros["offset"], parametros["limit"]) == ("25", "26")
    assert respuesta.text.count("Lucía Peña") == 25
    assert "Anterior" in respuesta.text and "Siguiente" in respuesta.text


def test_el_nombre_se_escapa_en_html(client, supabase):
    supabase.responde("GET", TABLA, [{**LUCIA, "nombre": "<script>x</script>"}])
    assert "<script>x" not in client.get("/pacientes").text


FORMULARIO = {
    "nombre": "  Lucía   Peña ",
    "telefono": "600 11-12 22",
    "email": "",
    "estado": "activo",
}
REPETIDO = {"code": "23505", "message": "duplicate key value violates unique constraint"}


def test_ficha(client, supabase):
    supabase.responde("GET", TABLA, [LUCIA])
    supabase.responde("GET", "/rest/v1/notas", [])
    supabase.responde("GET", "/rest/v1/citas", [])
    respuesta = client.get(f"/pacientes/{ID}")
    assert "Lucía Peña" in respuesta.text and "Sin correo" in respuesta.text
    assert supabase.peticiones[0].url.params["id"] == f"eq.{ID}"


@pytest.mark.parametrize("accion", ["", "/editar"])
def test_paciente_inexistente(client, supabase, accion):
    supabase.responde("GET", TABLA, [])
    assert client.get(f"/pacientes/{ID}{accion}").status_code == 404


def test_editar_muestra_los_datos_sin_modificar(client, supabase):
    supabase.responde("GET", TABLA, [LUCIA])
    assert 'value="600111222"' in client.get(f"/pacientes/{ID}/editar").text
    assert [p.method for p in supabase.peticiones] == ["GET"]


def test_editar_normaliza_y_repetir_no_da_error(client, supabase):
    for _ in range(2):
        supabase.responde("PATCH", TABLA, [LUCIA])
        respuesta = client.enviar(f"/pacientes/{ID}/editar", FORMULARIO)
        assert respuesta.location == f"/pacientes/{ID}"
    assert supabase.peticiones[0].url.params["id"] == f"eq.{ID}"
    assert supabase.cuerpo() == {
        "nombre": "Lucía Peña",
        "telefono": "600111222",
        "email": None,
        "estado": "activo",
    }
    # Dos envíos seguidos muestran un solo aviso
    supabase.responde("GET", TABLA, [LUCIA])
    supabase.responde("GET", "/rest/v1/notas", [])
    supabase.responde("GET", "/rest/v1/citas", [])
    assert client.get(f"/pacientes/{ID}").text.count("Cambios guardados") == 1


def test_editar_con_telefono_repetido(client, supabase):
    supabase.responde("PATCH", TABLA, REPETIDO, estado=409)
    respuesta = client.enviar(f"/pacientes/{ID}/editar", FORMULARIO)
    assert respuesta.status_code == 409
    assert "Ya existe un paciente con ese teléfono" in respuesta.text
    assert 'value="Lucía Peña"' in respuesta.text


def test_editar_inexistente(client, supabase):
    supabase.responde("PATCH", TABLA, [])
    assert client.enviar(f"/pacientes/{ID}/editar", FORMULARIO).status_code == 404


@pytest.mark.parametrize(
    ("campo", "valor", "mensaje"),
    [
        ("nombre", " ", "Escribe el nombre"),
        ("telefono", "123", "Escribe un teléfono válido"),
        ("telefono", "٦٠٠١١١٢٢٢", "Escribe un teléfono válido"),
        ("email", "sin-arroba", "no es válido"),
        ("estado", "otro", "Elige un estado"),
    ],
)
def test_formulario_no_valido_no_llama_a_supabase(client, supabase, campo, valor, mensaje):
    respuesta = client.enviar(f"/pacientes/{ID}/editar", {**FORMULARIO, campo: valor})
    assert respuesta.status_code == 400
    assert mensaje in respuesta.text
    assert supabase.peticiones == []


ALTA = {**FORMULARIO, "id": ID}
CREADA = {**LUCIA, "estado": "activo"}


def test_el_formulario_de_alta_lleva_un_id(client):
    html = client.get("/pacientes/nuevo").text
    assert 'name="id" value="' in html


def test_alta(client, supabase):
    supabase.responde("POST", TABLA, [CREADA], estado=201)
    assert client.enviar("/pacientes/nuevo", ALTA).location == f"/pacientes/{ID}"
    assert supabase.cuerpo()["id"] == ID


def test_doble_envio_del_alta_no_da_error(client, supabase):
    supabase.responde("POST", TABLA, REPETIDO, estado=409)
    supabase.responde("GET", TABLA, [CREADA])
    respuesta = client.enviar("/pacientes/nuevo", ALTA)
    assert respuesta.status_code == 302
    assert respuesta.location == f"/pacientes/{ID}"


def test_reenviar_el_alta_con_otros_datos_lleva_a_editar(client, supabase):
    supabase.responde("POST", TABLA, REPETIDO, estado=409)
    supabase.responde("GET", TABLA, [CREADA])
    respuesta = client.enviar("/pacientes/nuevo", {**ALTA, "nombre": "Lucía Peña Gil"})
    assert "ya estaba creado" in respuesta.text
    assert 'value="Lucía Peña Gil"' in respuesta.text
    assert f'action="/pacientes/{ID}/editar"' in respuesta.text


def test_alta_con_telefono_de_otro_paciente(client, supabase):
    supabase.responde("POST", TABLA, REPETIDO, estado=409)
    supabase.responde("GET", TABLA, [])
    respuesta = client.enviar("/pacientes/nuevo", ALTA)
    assert respuesta.status_code == 409
    assert "Ya existe un paciente con ese teléfono" in respuesta.text


def test_la_baja_pide_confirmacion_sin_modificar(client, supabase):
    supabase.responde("GET", TABLA, [LUCIA])
    supabase.responde("GET", "/rest/v1/citas", [])
    html = client.get(f"/pacientes/{ID}/baja").text
    assert "Sí, dar de baja" in html and "citas pendientes" not in html
    assert {p.method for p in supabase.peticiones} == {"GET"}


def test_baja_y_doble_envio(client, supabase):
    for _ in range(2):
        supabase.responde("PATCH", TABLA, [{**LUCIA, "estado": "inactivo"}])
        assert client.enviar(f"/pacientes/{ID}/baja").location == f"/pacientes/{ID}"
        assert supabase.cuerpo() == {"estado": "inactivo"}
    supabase.responde("GET", TABLA, [{**LUCIA, "estado": "inactivo"}])
    supabase.responde("GET", "/rest/v1/notas", [])
    supabase.responde("GET", "/rest/v1/citas", [])
    html = client.get(f"/pacientes/{ID}").text
    assert html.count("Paciente dado de baja") == 1
    assert f"/pacientes/{ID}/baja" not in html


def test_baja_de_un_paciente_inexistente(client, supabase):
    supabase.responde("PATCH", TABLA, [])
    assert client.enviar(f"/pacientes/{ID}/baja").status_code == 404


@pytest.mark.parametrize("ruta", ["nuevo", f"{ID}/editar", f"{ID}/baja"])
def test_sin_csrf_no_se_modifica_nada(client, supabase, ruta):
    respuesta = client.post(f"/pacientes/{ruta}", data=ALTA)
    assert respuesta.location == f"/pacientes/{ruta}"
    assert supabase.peticiones == []


@pytest.mark.parametrize("ruta", ["", "/nuevo", f"/{ID}", f"/{ID}/editar", f"/{ID}/baja"])
def test_todas_las_paginas_exigen_sesion(app, ruta):
    assert app.test_client().get(f"/pacientes{ruta}").location == "/login"
