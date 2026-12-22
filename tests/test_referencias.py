"""Planillas sintéticas con la misma forma que las de Aduanas."""

import duckdb
import pytest

from expochile.referencias import (
    ErrorReferencia,
    _escribir,
    codigo_arancelario,
    leer_catalogo,
    leer_clasificador,
    leer_correlacion,
    leer_oficial,
    revisar_suma,
)


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [("0303.8961", "03038961"), ("03038961", "03038961"), (" 0303.8961 ", "03038961"),
     ("0", None), (None, None), ("3306900", None)],
)  # fmt: skip
def test_codigo_arancelario(valor, esperado):
    assert codigo_arancelario(valor) == esperado


def test_catalogo():
    filas = [
        (None, None, None),
        (None, "ADUANA (Anexo)", None),
        (None, "COD_ADUANA", "NOMBRE_ADUANA"),
        (None, 3, "Arica"),
        (None, 7, "Iquique "),
        (None, None, None),
        (None, "Ir a Listado de Tablas", None),
    ]
    assert leer_catalogo(filas, ["codigo", "nombre"], "Aduanas") == [
        ("3", "Arica"),
        ("7", "Iquique"),
    ]


def test_catalogo_con_codigo_repetido():
    filas = [("COD_X", "NOMBRE"), (1, "a"), (1, "b")]
    with pytest.raises(ErrorReferencia, match="repetidos"):
        leer_catalogo(filas, ["codigo", "nombre"], "X")


def test_clasificador_ignora_filas_sin_codigo():
    filas = [
        ("CAP", "ARANCEL ", "MINER/NOMINER", "NIVEL 1 EXPORT V2", "NIVEL 2 EXPORT V2"),
        ("74", "74031100", "Minero", "Minería", "Cobre"),
        ("0", "0", "No minero", "Resto", "Resto"),
        (None, None, None, None, None),
    ]
    assert leer_clasificador(filas, 2022) == [(2022, "74031100", "Minero", "Minería", "Cobre")]


def test_correlacion_conserva_explicaciones():
    filas = [
        ("2017", "2022"),
        ("0101.2100", "0101.2100"),
        ("3603.0090", "Ítem suprimido"),
        ("0101.2100", "0101.2100"),
    ]
    assert leer_correlacion(filas, 2017, 2022, 0, 1) == [
        (2017, 2022, "01012100", "01012100", ""),
        (2017, 2022, "36030090", "", "Ítem suprimido"),
    ]


def planilla(total_enero):
    return [
        (None, "EXPORTACIONES", None, None),
        (None, "Código", "Enero - 2024", "Febrero - 2024"),
        (None, "01012100", 10.0, None),
        (None, "74031100", 5.5, 2),
        (None, "Total general", total_enero, 2),
        (None, "Fuente: Aduanas", None, None),
    ]


def test_tabla_oficial_mensual():
    detalle, totales = leer_oficial(planilla(15.5), "monto", "mensual", "x")
    assert len(detalle) == 4
    assert detalle[0] == ("monto", "mensual", 2024, 1, 1, "01012100", 10.0)
    assert [t[6] for t in totales] == [15.5, 2]
    revisar_suma(detalle, totales, "x")


def test_tabla_oficial_que_no_suma():
    detalle, totales = leer_oficial(planilla(99.0), "monto", "mensual", "x")
    with pytest.raises(ErrorReferencia, match="no suma el total"):
        revisar_suma(detalle, totales, "x")


def test_tabla_oficial_sin_total():
    with pytest.raises(ErrorReferencia, match="fila de total"):
        leer_oficial(planilla(15.5)[:4], "monto", "mensual", "x")


def test_parquet_conserva_ceros_y_vacios(tmp_path):
    ruta = tmp_path / "t.parquet"
    columnas = {"codigo": "VARCHAR", "nota": "VARCHAR"}
    assert _escribir(ruta, columnas, [("01012100", ""), ("02", 'dice "x", y\nsigue')]) == 2
    with duckdb.connect() as con:
        filas = con.read_parquet(str(ruta)).fetchall()
    assert filas == [("01012100", None), ("02", 'dice "x", y\nsigue')]
