"""Pruebas contra ejemplos del Export and Import Price Index Manual (FMI, 2009)."""

import csv
import math
import random
from pathlib import Path

import pytest

from expochile.ivu import (
    Celda,
    acumular,
    descomponer,
    fisher,
    media_logaritmica,
    montgomery_vartia,
    terminos,
    tornqvist,
)

DATOS_FMI = Path(__file__).with_name("datos_fmi_23.csv")


def test_tabla_6_2():
    # Ítems 1 a 3. El manual redondea a 27 el valor unitario del ítem 3 en t.
    celdas = [Celda(300, 1200, 6, 20), Celda(450, 450, 10, 10), Celda(1200, 600, 30, 600 / 27)]
    porcentajes = [100 * x for x in fisher(celdas)[:3]]
    assert porcentajes == pytest.approx((83.08, 96.20, 89.40), abs=0.005)


@pytest.fixture(scope="module")
def estacional():
    datos = {}
    with DATOS_FMI.open(encoding="utf-8") as archivo:
        for f in csv.DictReader(archivo):
            clave = (int(f["anio"]), int(f["mes"]), int(f["producto"]))
            datos[clave] = (float(f["precio"]), float(f["cantidad"]))
    return datos


def eslabon(datos, base, actual):
    """Cada producto en cada mes es un producto anual distinto (§23.35)."""
    return fisher(
        Celda(p0 * q0, p1 * q1, q0, q1)
        for (anio, mes, producto), (p0, q0) in datos.items()
        if anio == base
        for p1, q1 in [datos[actual, mes, producto]]
    )


@pytest.mark.parametrize(
    ("anio", "esperado"),
    [(1971, (1.1008, 1.0961, 1.0984)), (1972, (1.2091, 1.1884, 1.1987)),
     (1973, (1.4144, 1.3536, 1.3837))],
)  # fmt: skip
def test_tabla_23_14_base_fija(estacional, anio, esperado):
    assert eslabon(estacional, 1970, anio)[:3] == pytest.approx(esperado, abs=5e-5)


def test_tabla_23_16_encadenado(estacional):
    esperados = {1971: (1.1008, 1.0961, 1.0984), 1972: (1.2052, 1.1949, 1.2001),
                 1973: (1.3994, 1.3791, 1.3892)}  # fmt: skip
    acumulado = [1.0, 1.0, 1.0]
    for anio, esperado in esperados.items():
        indice = eslabon(estacional, anio - 1, anio)
        acumulado = [a * b for a, b in zip(acumulado, indice[:3], strict=True)]
        assert acumulado == pytest.approx(esperado, abs=6e-5)


@pytest.fixture
def celdas():
    azar = random.Random(1)
    return [Celda(*(azar.uniform(1, 1000) for _ in range(4))) for _ in range(200)]


def test_la_ponderacion_por_fob_equivale_a_la_forma_con_cantidades(celdas):
    u0 = [c.v0 / c.q0 for c in celdas]
    u1 = [c.v1 / c.q1 for c in celdas]
    laspeyres = sum(b * c.q0 for b, c in zip(u1, celdas, strict=True)) / sum(c.v0 for c in celdas)
    paasche = sum(c.v1 for c in celdas) / sum(a * c.q1 for a, c in zip(u0, celdas, strict=True))
    assert fisher(celdas)[:2] == pytest.approx((laspeyres, paasche), rel=1e-12)


def test_no_depende_de_la_unidad_de_cada_producto(celdas):
    # Cada producto cambia de unidad con su propio factor, igual en ambos años.
    otras = [c._replace(q0=c.q0 * k, q1=c.q1 * k) for k, c in enumerate(celdas, start=1)]
    assert fisher(otras) == pytest.approx(fisher(celdas), rel=1e-12)
    assert descomponer(otras) == pytest.approx(descomponer(celdas), rel=1e-9)


def test_identidades(celdas):
    indice = fisher(celdas)
    assert indice.fisher * indice.cantidad == pytest.approx(indice.valor, rel=1e-12)
    variacion = sum(c.v1 - c.v0 for c in celdas)
    assert sum(descomponer(celdas)) == pytest.approx(variacion, rel=1e-9)


def test_lmdi_resuelto_a_mano():
    # V pasa de 100 a 400: el valor unitario se duplica y la cantidad también.
    # L = 300 / ln 4, y cada efecto es L · ln 2 = 150.
    assert descomponer([Celda(100, 400, 10, 20)]) == pytest.approx((150, 150))
    # Solo sube la cantidad.
    assert descomponer([Celda(100, 200, 10, 20)]) == pytest.approx((0, 100))


def test_tornqvist_resuelto_a_mano():
    # Participaciones 1/4 y 3/4 antes, 1/2 y 1/2 después; relativos 2 y 1/2.
    una = acumular([terminos(Celda(100, 300, 10, 15)), terminos(Celda(300, 300, 10, 20))])
    assert tornqvist(una) == pytest.approx(2 ** ((0.25 + 0.5) / 2) * 0.5 ** ((0.75 + 0.5) / 2))


def test_montgomery_vartia_cumple_la_inversion_de_factores(celdas):
    """Índice de valor unitario por índice de cantidad da la variación del valor."""
    sumas = acumular(terminos(c) for c in celdas)
    cantidad = montgomery_vartia(sumas._replace(valor_unitario=sumas.cantidad))
    assert montgomery_vartia(sumas) * cantidad == pytest.approx(sumas.v1 / sumas.v0)
    # Con una sola celda es su relativo. Con varias no cumple proporcionalidad: sus
    # ponderadores suman menos de 1 si las celdas cambian de peso.
    una = acumular([terminos(Celda(100, 180, 10, 12))])
    assert montgomery_vartia(una) == pytest.approx(1.5)
    iguales = [c._replace(v1=c.v0 / c.q0 * c.q1 * 1.2) for c in celdas]
    assert fisher(iguales).fisher == pytest.approx(1.2)
    assert 1 < montgomery_vartia(acumular(terminos(c) for c in iguales)) < 1.2


def test_media_logaritmica():
    assert media_logaritmica(5, 5) == 5
    assert media_logaritmica(4, 1) == pytest.approx(3 / math.log(4))


@pytest.mark.parametrize("celdas", [[], [Celda(1, 1, 0, 1)], [Celda(1, -1, 1, 1)]])
def test_rechaza_celdas_no_validas(celdas):
    with pytest.raises(ValueError):
        fisher(celdas)
