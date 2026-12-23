"""Pruebas de las opciones de cálculo que usan las variantes de la serie."""

import pytest
from conftest import fila

from expochile import atipicos, celdas, familias, indices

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


def test_variantes_de_la_regla_de_atipicos(conexion):
    """Mediana de 1 dólar por unidad, sin dispersión: el límite es 2 veces la mediana."""
    con = conexion([
        *(fila(2024, 1, "08061010", str(i), 100, 100) for i in range(30)),
        fila(2024, 1, "08061010", "x5", 100, 20),
        fila(2024, 1, "08061010", "x1000", 100, 0.1),
        fila(2024, 1, "08061010", "neto", 100, 100, peso_bruto=10),
    ], marcar=True)  # fmt: skip

    def marcados(filas):
        consulta = f"SELECT pais FROM ({filas}) WHERE atipico IS NOT NULL ORDER BY pais"
        return [p for (p,) in con.execute(consulta).fetchall()]

    assert marcados(ARCHIVO) == ["neto", "x1000", "x5"]
    assert marcados(atipicos.con_limites(3.0, 2.0, 100.0)) == ["neto", "x1000", "x5"]
    # Solo cambia la condición del valor unitario: el peso imposible sigue marcado.
    assert marcados(atipicos.con_limites(0.0, 100.0, 100.0)) == ["neto", "x1000"]
    assert marcados(atipicos.TODOS) == marcados(atipicos.ESTIMADA) == []
    estimadas = con.execute(
        f"SELECT pais, fob, cantidad FROM ({atipicos.ESTIMADA}) WHERE length(pais) > 2 ORDER BY 1"
    ).fetchall()
    assert estimadas == [("neto", 100, pytest.approx(100)), ("x1000", 100, pytest.approx(100))]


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


@pytest.mark.parametrize(
    ("oficial", "factor"),
    [
        (1000, 1.0),  # la tabla oficial conserva el registro atípico
        (100, 1.0),  # lo corrigió
        (1010, 1.1),  # lo conserva y además revisa el resto
        (110, 1.1),  # lo corrigió y además revisa el resto
        (None, 1.0),  # la tabla no trae el código
    ],
)
def test_factor_oficial_con_registros_atipicos(conexion, oficial, factor):
    """100 dólares en registros normales y 900 en uno atípico."""
    con = conexion([
        *(fila(2023, 1, "08061010", str(i), 5, 5) for i in range(20)),
        fila(2023, 1, "08061010", "malo", 900, 5),
    ], marcar=True)  # fmt: skip
    con.execute("CREATE TABLE anios_mensuales (anio INTEGER)")
    con.execute(
        "CREATE TABLE oficial_codigo AS SELECT 'monto' AS medida, 'anual' AS frecuencia, "
        "2023 AS anio, CAST(NULL AS INTEGER) AS mes, '08061010' AS concepto, "
        "CAST($1 AS DOUBLE) AS valor",
        [oficial],
    )
    con.execute(indices.FACTORES)
    assert con.execute("SELECT factor_fob FROM factores").fetchall() == [(pytest.approx(factor),)]
