def test_salud_sin_sesion_ni_supabase(client, supabase):
    respuesta = client.get("/salud")
    assert respuesta.status_code == 200
    assert respuesta.mimetype == "application/json"
    assert respuesta.json == {"estado": "ok"}
    assert "Set-Cookie" not in respuesta.headers
    assert supabase.peticiones == []


def test_salud_no_renueva_una_sesion_caducada(client, supabase):
    respuesta = client.entrar(caduca_en=-10).get("/salud")
    assert respuesta.json == {"estado": "ok"}
    assert "Set-Cookie" not in respuesta.headers
    assert supabase.peticiones == []
