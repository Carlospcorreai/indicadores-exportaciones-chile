"""Pruebas de la comparación mensual del cobre con el precio internacional."""

import csv
import random
from collections import Counter

import pytest
from conftest import fila

from expochile import cli, cobre, configuracion, informe
from expochile.cobre import Mes

PARAMETROS = configuracion.cargar()
REGLAS = PARAMETROS["precio_cobre"]
PRODUCTOS = ("Cobre refinado", "Concentrados de cobre")


@pytest.fixture(scope="module")
def publicados():
    with (cli.INFORME / "datos" / "cobre_mensual.csv").open(encoding="utf-8") as archivo:
        return [
            {c: v if c in ("producto", "causa") else float(v) if v else None for c, v in f.items()}
            for f in csv.DictReader(archivo)
        ]


@pytest.mark.parametrize(
    ("mes", "causa"),
    [
        (Mes(0.02, 0.0, 0.001, 0, 0.02, 0.02), cobre.MENOR),
        (Mes(-0.20, 0.01, 0.001, 0, None, None), cobre.REGISTRO),
        # El registro que más influye no es anómalo, o su efecto no alcanza.
        (Mes(-0.20, 0.01, 0.9, 0, None, None), cobre.SIN_CAUSA),
        (Mes(-0.20, -0.15, 0.001, 0, None, None), cobre.SIN_CAUSA),
        (Mes(0.10, 0.10, 1, 0.9, 0.11, None), cobre.PROVISORIO),
        # Un mes provisorio aún no recoge el precio posterior.
        (Mes(0.10, 0.10, 1, 0.9, -0.11, 0.11), cobre.SIN_CAUSA),
        (Mes(0.10, 0.10, 1, 0, -0.01, 0.06), cobre.POSTERIOR),
        (Mes(0.10, 0.10, 1, 0, 0.06, 0.04), cobre.ANTERIOR),
        (Mes(-0.10, -0.10, 1, 0, -0.06, -0.06), cobre.VECINOS),
        (Mes(-0.10, -0.10, 1, 0, 0.06, 0.06), cobre.SIN_CAUSA),
    ],
)
def test_reglas_de_causa(mes, causa):
    assert cobre.explicar(mes, REGLAS) == causa


def test_una_cantidad_multiplicada_por_mil_se_reconoce(conexion):
    """Precio de US$ 8 por kilo; en febrero un registro anota mil veces su cantidad."""
    datos = []
    for mes in (1, 2, 3):
        datos += [fila(2023, mes, "74031100", p, 8e6, 1e6, modalidad_venta="1") for p in "AB"]
        datos.append(fila(2023, mes, "26030000", "A", 2e6, 1e6, modalidad_venta="2"))
    datos.append(fila(2023, 2, "74031100", "C", 8e3, 1e6, modalidad_venta="1"))
    precios = {(2023, m): 8000.0 for m in range(1, 5)}
    filas = [
        dict(zip(cobre.COLUMNAS, f, strict=True))
        for f in cobre.comparar(conexion(datos), precios, REGLAS)
    ]
    assert Counter(f["producto"] for f in filas) == dict.fromkeys(PRODUCTOS, 3)
    refinado = [f for f in filas if f["producto"] == "Cobre refinado"]
    assert [f["causa"] for f in refinado] == [cobre.MENOR, cobre.REGISTRO, cobre.MENOR]
    febrero = refinado[1]
    assert febrero["diferencia"] == pytest.approx(16.008 / 3 / 8 - 1)
    assert febrero["registro_valor_unitario"] == pytest.approx(8)
    assert febrero["registro_peso_neto_t"] == pytest.approx(1000)
    assert febrero["diferencia_sin_registro"] == pytest.approx(0)
    # Un solo registro en el mes: no hay con qué comparar al excluirlo.
    concentrado = [f for f in filas if f["producto"] == "Concentrados de cobre"][0]
    assert concentrado["registro_valor_unitario"] is None
    assert concentrado["valor_unitario"] == pytest.approx(2000)
    # Venta bajo condición con el mismo valor original: sigue provisoria.
    assert (concentrado["parte_sin_ajuste"], febrero["parte_sin_ajuste"]) == (1, 0)


def test_estan_todos_los_meses(publicados):
    periodo = PARAMETROS["periodo"]
    esperados = [
        (a, m) for a in configuracion.anios(PARAMETROS) for m in range(1, 13)
        if a < periodo["anio_final"] or m <= periodo["ultimo_mes_anio_final"]
    ]  # fmt: skip
    for producto in PRODUCTOS:
        meses = [(f["anio"], f["mes"]) for f in publicados if f["producto"] == producto]
        assert meses == esperados


def test_las_cifras_mensuales_reproducen_el_indice_publicado(publicados):
    x = informe.Lector({"cobre_mensual": publicados}, PARAMETROS)
    with (cli.INFORME / "datos" / "indices.csv").open(encoding="utf-8") as archivo:
        fisher = {
            int(f["anio"]): float(f["fisher"]) for f in csv.DictReader(archivo)
            if (f["subindice"], f["variante"]) == ("Cobre refinado", "principal") and f["fisher"]
        }  # fmt: skip
    for anio in range(2013, 2026):
        assert x.ivu_refinado(anio) == pytest.approx(fisher[anio], abs=0.002)


@pytest.mark.parametrize(("producto", "minimo"), [("Cobre refinado", 11), (PRODUCTOS[1], 9)])
def test_el_precio_de_otro_mes_explica_mas_que_el_azar(publicados, producto, minimo):
    """Reparte al azar los cambios de precio entre los 12 meses con mayor diferencia."""
    filas = [f for f in publicados if f["producto"] == producto]
    cambios = [
        (f["cambio_precio_anterior"], f["cambio_precio_posterior"]) for f in filas
        if None not in (f["cambio_precio_anterior"], f["cambio_precio_posterior"])
    ]  # fmt: skip
    mayores = sorted(filas, key=lambda f: -abs(f["diferencia"]))[:12]
    mayores = [f for f in mayores if f["causa"] != cobre.REGISTRO]

    def explicados(pares):
        return sum(
            cobre.explicar(
                Mes(f["diferencia"], None, None, f["parte_sin_ajuste"], *par), REGLAS
            ) != cobre.SIN_CAUSA
            for f, par in zip(mayores, pares, strict=True)
        )  # fmt: skip

    observado = explicados(
        [(f["cambio_precio_anterior"], f["cambio_precio_posterior"]) for f in mayores]
    )
    azar = random.Random(1)
    simulados = sorted(explicados(azar.choices(cambios, k=len(mayores))) for _ in range(2000))
    print(producto, observado, "de", len(mayores), "| azar", sum(simulados) / 2000, simulados[1900])
    assert observado == minimo
    assert observado > simulados[1980]
