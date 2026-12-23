"""Pruebas de las opciones de cálculo que usan las variantes de la serie."""

from conftest import fila

from expochile import base, celdas, familias, indices

ARCHIVO = "SELECT * FROM exportaciones"


def pareadas(con):
    return con.execute(
        "SELECT codigo, pais, periodo, v0, v1 FROM celdas WHERE estado = 'pareada' ORDER BY ALL"
    ).fetchall()


def test_anio_completo_une_los_meses(conexion):
    con = conexion([
        fila(2023, 1, "08061010", "A", 10, 5), fila(2024, 3, "08061010", "A", 12, 5),
        fila(2023, 4, "08061010", "B", 20, 5), fila(2024, 4, "08061010", "B", 30, 5),
    ])  # fmt: skip
    celdas.construir(con, 2024, ARCHIVO)
    assert pareadas(con) == [("08061010", "B", 4, 20, 30)]
    celdas.construir(con, 2024, ARCHIVO, frecuencia="anio")
    assert pareadas(con) == [("08061010", "A", 0, 10, 12), ("08061010", "B", 0, 20, 30)]


def test_seis_digitos_une_codigos_de_la_misma_subpartida(conexion):
    con = conexion([
        fila(2023, 1, "08061010", "A", 10, 5), fila(2024, 1, "08061090", "A", 12, 5),
        fila(2024, 1, "08061010", "B", 1, 5),
    ])  # fmt: skip
    celdas.construir(con, 2024, ARCHIVO)
    assert pareadas(con) == []
    celdas.construir(con, 2024, ARCHIVO, seis_digitos=True)
    assert pareadas(con) == [("080610", "A", 1, 10, 12)]


def test_comparacion_directa_une_todas_las_correlaciones(conexion):
    con = conexion([
        fila(2017, 1, "28369120", "A", 10, 5), fila(2024, 1, "28369130", "A", 20, 5),
        fila(2017, 1, "08061010", "A", 10, 5), fila(2024, 1, "08061010", "A", 30, 5),
    ])  # fmt: skip
    con.execute(
        "CREATE OR REPLACE TEMP VIEW correlacion_arancel AS SELECT * FROM (VALUES "
        "(2017, 2020, '28369120', '28369125'), (2020, 2022, '28369125', '28369130'), "
        "(2017, 2020, '08061010', '08061010'), (2020, 2022, '08061010', '08061010')) "
        "AS t(version_origen, version_destino, codigo_origen, codigo_destino)"
    )
    familias.crear_directa(con, 2017, 2024)
    # El código intermedio no aparece y el que no cambió no necesita familia.
    assert con.execute("SELECT * FROM familias WHERE eslabon = 2024 ORDER BY anio").fetchall() == [
        (2024, 2017, "28369120", "28369130", "1 a 1"),
        (2024, 2024, "28369130", "28369130", "1 a 1"),
    ]
    celdas.construir(con, 2024, ARCHIVO, anio_anterior=2017)
    assert [f[0] for f in pareadas(con)] == ["08061010", "28369130"]


def test_sin_inverosimiles_quita_solo_los_marcados(conexion, parametros):
    con = conexion([
        *(fila(2024, m, "08061010", "A", 1e6, 1e6) for m in range(1, 8)),
        fila(2024, 8, "08061010", "A", 50e6, 1e6, fob_original=0.5e6),
        fila(2024, 9, "08061010", "A", 50e6, 1e6),
        fila(2024, 10, None, "A", 5, None),
    ])  # fmt: skip
    for nombre, valor in parametros["registros_inverosimiles"].items():
        celdas.fijar(con, nombre, valor)
    filas = con.execute(base.leer_sql("sin_inverosimiles")).fetchall()
    meses = con.execute(f"SELECT mes FROM ({base.leer_sql('sin_inverosimiles')}) ORDER BY 1")
    assert [m for (m,) in meses.fetchall()] == [1, 2, 3, 4, 5, 6, 7, 9, 10]
    assert len(filas) == 9


def test_factores_oficiales_por_mes_o_por_anio(conexion):
    con = conexion([
        fila(2018, 1, "74031100", "A", 100, 10), fila(2018, 2, "74031100", "A", 100, 10),
        fila(2023, 1, "74031100", "A", 100, 10), fila(2023, 2, "74031100", "A", 300, 10),
        fila(2025, 1, "74031100", "A", 100, 10),
    ])  # fmt: skip
    con.execute("CREATE TABLE anios_mensuales AS SELECT 2018 AS anio")
    con.execute(
        "CREATE TABLE oficial_codigo AS SELECT * FROM (VALUES "
        "('monto', 'mensual', 2018, 1, '74031100', 110.0), "
        "('monto', 'mensual', 2018, 2, '74031100', 100.0), "
        "('monto', 'anual', 2018, NULL, '74031100', 999.0), "
        "('monto', 'anual', 2023, NULL, '74031100', 200.0), "
        "('monto', 'mensual', 2023, 1, '74031100', 999.0)) "
        "AS t(medida, frecuencia, anio, mes, concepto, valor)"
    )
    con.execute(indices.FACTORES)
    factores = con.execute("SELECT anio, mes, factor_fob FROM factores ORDER BY ALL").fetchall()
    assert factores == [(2018, 1, 1.1), (2018, 2, 1.0), (2023, None, 0.5)]
