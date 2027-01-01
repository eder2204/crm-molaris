"""Lectura y validación de la configuración."""

from collections.abc import Mapping

VARIABLES = ("SUPABASE_URL", "SUPABASE_KEY", "FLASK_SECRET_KEY")


class ConfiguracionInvalida(RuntimeError):
    """Falta una variable o su valor no es válido. El mensaje nunca incluye el valor."""


def leer_config(entorno: Mapping[str, str]) -> dict[str, str]:
    valores = {nombre: (entorno.get(nombre) or "").strip() for nombre in VARIABLES}
    faltan = [nombre for nombre, valor in valores.items() if not valor]
    if faltan:
        raise ConfiguracionInvalida(f"Faltan variables de entorno: {', '.join(faltan)}")
    return valores
