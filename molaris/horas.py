"""Horas: la base de datos trabaja en UTC y la web muestra Europe/Madrid."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

MADRID = ZoneInfo("Europe/Madrid")
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def ahora() -> datetime:
    return datetime.now(UTC)


def _en_rango(dia: date | datetime) -> bool:
    return 2000 <= dia.year <= 2100


def leer_inicio(texto: str) -> datetime | None:
    """Valor de un campo `datetime-local`, en hora de Madrid, convertido a UTC."""
    try:
        local = datetime.strptime(texto, "%Y-%m-%dT%H:%M")
    except ValueError:
        return None
    return local.replace(tzinfo=MADRID).astimezone(UTC) if _en_rango(local) else None


def leer_dia(texto: str) -> date | None:
    try:
        dia = date.fromisoformat(texto)
    except ValueError:
        return None
    return dia if _en_rango(dia) else None


def calcular_fin(inicio: datetime, minutos: int) -> datetime:
    return inicio + timedelta(minutes=minutos)


def inicio_del_dia(dia: date) -> datetime:
    """Medianoche de Madrid de ese día, en UTC."""
    return datetime.combine(dia, time(), MADRID).astimezone(UTC)


def en_madrid(valor: str | datetime) -> datetime:
    """Convierte una fecha de la base de datos, en texto ISO, a hora de Madrid."""
    if isinstance(valor, str):
        valor = datetime.fromisoformat(valor)
    return valor.astimezone(MADRID)


def hora(valor: str | datetime) -> str:
    return f"{en_madrid(valor):%H:%M}"


def fecha(valor: str | date | datetime) -> str:
    """Por ejemplo: jueves, 1 de julio de 2027."""
    dia = en_madrid(valor) if isinstance(valor, str | datetime) else valor
    return f"{DIAS[dia.weekday()]}, {dia.day} de {MESES[dia.month - 1]} de {dia.year}"
