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
