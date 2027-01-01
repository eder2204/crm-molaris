"""Punto de entrada: Vercel y `flask run` buscan aquí la variable `app`."""

from dotenv import load_dotenv

from molaris import create_app

load_dotenv()
app = create_app()
