"""Lectura y validación de la configuración."""

import base64
import binascii
import json
from collections.abc import Mapping
from urllib.parse import urlsplit

VARIABLES = ("SUPABASE_URL", "SUPABASE_KEY", "FLASK_SECRET_KEY")
LONGITUD_MINIMA_SECRETO = 32


class ConfiguracionInvalida(RuntimeError):
    """Falta una variable o su valor no es válido. El mensaje nunca incluye el valor."""


def _rol_del_jwt(clave: str) -> str | None:
    """Rol de una clave antigua de Supabase (JWT), o None si no se puede leer."""
    partes = clave.split(".")
    if len(partes) != 3:
        return None
    try:
        cuerpo = base64.urlsafe_b64decode(partes[1] + "=" * (-len(partes[1]) % 4))
        datos = json.loads(cuerpo)
    except (binascii.Error, ValueError):
        return None
    return datos.get("role") if isinstance(datos, dict) else None


def _validar_clave(clave: str) -> None:
    """Solo admite claves públicas: una secreta se saltaría RLS."""
    if clave.startswith("sb_publishable_"):
        return
    rol = None if clave.startswith("sb_") else _rol_del_jwt(clave)
    if rol == "anon":
        return
    if clave.startswith("sb_secret_") or rol == "service_role":
        raise ConfiguracionInvalida(
            "SUPABASE_KEY es una clave secreta. Usa la clave publicable (sb_publishable_...)."
        )
    raise ConfiguracionInvalida("SUPABASE_KEY no es una clave publicable de Supabase.")


def _validar_url(url: str) -> None:
    try:
        partes = urlsplit(url)
        valida = partes.scheme == "https" and bool(partes.hostname)
    except ValueError:
        valida = False
    if not valida:
        raise ConfiguracionInvalida("SUPABASE_URL debe ser una dirección https://.")


def leer_config(entorno: Mapping[str, str]) -> dict[str, str]:
    valores = {nombre: (entorno.get(nombre) or "").strip() for nombre in VARIABLES}
    faltan = [nombre for nombre, valor in valores.items() if not valor]
    if faltan:
        raise ConfiguracionInvalida(f"Faltan variables de entorno: {', '.join(faltan)}")
    _validar_url(valores["SUPABASE_URL"])
    _validar_clave(valores["SUPABASE_KEY"])
    if len(valores["FLASK_SECRET_KEY"]) < LONGITUD_MINIMA_SECRETO:
        raise ConfiguracionInvalida(
            f"FLASK_SECRET_KEY debe tener al menos {LONGITUD_MINIMA_SECRETO} caracteres."
        )
    return valores
