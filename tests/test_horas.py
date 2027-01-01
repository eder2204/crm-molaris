from datetime import UTC, date, datetime

import pytest

from molaris import horas


@pytest.mark.parametrize(
    ("texto", "hora_utc"),
    [("2027-01-15T10:00", 9), ("2027-07-15T10:00", 8)],  # invierno UTC+1, verano UTC+2
)
def test_de_madrid_a_utc_y_vuelta(texto, hora_utc):
    inicio = horas.leer_inicio(texto)
    assert (inicio.hour, inicio.tzinfo) == (hora_utc, UTC)
    assert horas.hora(inicio.isoformat()) == "10:00"


@pytest.mark.parametrize(
    "texto", ["", "mañana", "2027-02-30T10:00", "0001-01-01T00:00", "9999-12-31T23:59"]
)
def test_inicio_no_valido(texto):
    assert horas.leer_inicio(texto) is None


@pytest.mark.parametrize("texto", ["", "ayer", "9999-12-31"])
def test_dia_no_valido(texto):
    assert horas.leer_dia(texto) is None


def test_fin_con_los_minutos_del_servicio():
    fin = horas.calcular_fin(horas.leer_inicio("2027-07-15T13:30"), 45)
    assert horas.hora(fin) == "14:15"


def test_fecha_en_espanol_y_cambio_de_dia():
    assert horas.fecha("2027-07-14T22:30:00+00:00") == "jueves, 15 de julio de 2027"
    assert horas.fecha(date(2027, 1, 2)) == "sábado, 2 de enero de 2027"
    assert horas.inicio_del_dia(date(2027, 7, 15)) == datetime(2027, 7, 14, 22, tzinfo=UTC)
