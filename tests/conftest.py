import pytest

from molaris import create_app

ENTORNO = {
    "SUPABASE_URL": "https://molaris.test",
    "SUPABASE_KEY": "sb_publishable_prueba",
    "FLASK_SECRET_KEY": "solo-para-pruebas",
}


@pytest.fixture
def app():
    app = create_app(ENTORNO)
    app.config["TESTING"] = True
    return app


@pytest.fixture
def client(app):
    return app.test_client()
