import duckdb
import pytest
from conftest import fila

from expochile import celdas, indicadores, resultados, validacion


@pytest.fixture
def filas():
    datos = []
    for mes in (1, 2):
        for aduana in ("1", "2"):
            datos += [
                fila(2023, mes, "74031100", "A", 100, 10, aduana=aduana),
                fila(2024, mes, "74031100", "B", 200, 10, aduana=aduana),
                fila(2023, mes, "08061010", "A", 50, 10, aduana=aduana),
                fila(2024, mes, "08061010", "A", 50, 5, aduana=aduana),
            ]
    return [
        *datos,
        fila(2024, 1, "28369130", "A", 30, 3),
        fila(2024, 1, "08061010", "B", 20, 2),
        fila(2023, 1, "84749090", "A", 5, 1),
    ]


def test_descomposicion_suma_la_variacion(conexion, filas):
    con = conexion(filas)
    celdas.construir(con, 2024, resultados.ARCHIVO)
    partes = {
        s: valores
        for s, v, *valores in _descomposicion(con, ["Cobre refinado", "No cobre", "Total"])
        if v == "principal"
    }
    # Cátodos: se duplica el valor unitario. Uvas: se duplica y la cantidad baja a la mitad.
    assert partes["Cobre refinado"] == pytest.approx([400, 800, 400, 400, 0, 0, 0, 0])
    assert partes["No cobre"][2] == pytest.approx(45)
    assert partes["No cobre"][5:] == pytest.approx([30, 20, -5])
    assert sum(partes["No cobre"][3:]) == pytest.approx(45)
    assert partes["Total"][2] == pytest.approx(445)


def _descomposicion(con, nombres):
    originales = dict(resultados.SUBINDICES)
    try:
        for nombre in set(originales) - set(nombres):
            del resultados.SUBINDICES[nombre]
        return resultados.descomposicion(con)
    finally:
        resultados.SUBINDICES.clear()
        resultados.SUBINDICES.update(originales)


def _oficial(con: duckdb.DuckDBPyConnection, registros):
    con.execute(
        "CREATE OR REPLACE TABLE oficial_codigo "
        "(medida VARCHAR, frecuencia VARCHAR, anio INTEGER, mes INTEGER, "
        "concepto VARCHAR, valor DOUBLE)"
    )
    con.executemany("INSERT INTO oficial_codigo VALUES (?, ?, ?, ?, ?, ?)", registros)


def test_variante_revisada_aplica_el_factor_por_codigo(conexion, filas):
    con = conexion(filas)
    # La cifra revisada de 2024 es 10% mayor en valor y 25% mayor en peso.
    _oficial(con, [
        ("monto", "anual", 2024, None, "74031100", 880), ("peso", "anual", 2024, None, "74031100", 50),
        ("monto", "anual", 2023, None, "74031100", 400), ("peso", "anual", 2023, None, "74031100", 40),
    ])  # fmt: skip
    resultados.cargar_factores(con, "anual")
    celdas.construir(con, 2024, resultados.REVISADO)
    sumas = con.execute(
        "SELECT sum(v0), sum(v1), sum(q0), sum(q1) FROM celdas WHERE codigo = '74031100'"
    ).fetchall()[0]
    assert sumas == pytest.approx((400, 880, 40, 50))
    # Un código sin cifra oficial queda igual, y no se pierden ni repiten filas.
    assert con.execute("SELECT count(*) FROM filas_ivu").fetchall()[0][0] == len(filas)


def test_factor_mensual_solo_afecta_su_mes(conexion, filas):
    con = conexion(filas)
    _oficial(con, [
        ("monto", "mensual", 2024, 1, "74031100", 600), ("peso", "mensual", 2024, 1, "74031100", 20),
    ])  # fmt: skip
    resultados.cargar_factores(con, "mensual")
    celdas.construir(con, 2024, resultados.REVISADO)
    valores = con.execute(
        "SELECT periodo, v1 FROM celdas WHERE codigo = '74031100' ORDER BY 1"
    ).fetchall()
    assert valores == [(1, pytest.approx(600)), (2, pytest.approx(400))]


def test_validacion_detecta_diferencias_y_faltantes(conexion):
    con = conexion([
        fila(2024, 1, "08061010", "A", 100, 10), fila(2024, 1, "74031100", "A", 100, 10),
        fila(2024, 1, "00250000", "A", 7, None, tipo_operacion="999"),
    ])  # fmt: skip
    _oficial(con, [
        ("monto", "mensual", 2024, 1, "08061010", 100.4), ("peso", "mensual", 2024, 1, "08061010", 10),
        ("monto", "mensual", 2024, 1, "74031100", 150), ("peso", "mensual", 2024, 1, "74031100", 10),
        ("monto", "mensual", 2024, 1, "26030000", 9), ("peso", "mensual", 2024, 1, "26030000", 3),
    ])  # fmt: skip
    # El tipo 999 no es exportación y no aparece en la comparación.
    assert validacion.comparar(con, 1) == [
        (2024, "monto", 3, 2, 200.0, pytest.approx(259.4), 59.0),
        (2024, "peso", 3, 1, 20.0, 23.0, 3.0),
    ]


def test_indicadores(conexion, filas, tmp_path):
    con = conexion(filas)
    cuentas = indicadores.calcular(con, tmp_path)
    assert set(cuentas) == set(indicadores.INDICADORES)

    def leer(nombre, consulta):
        ruta = tmp_path / f"{nombre}.parquet"
        return con.execute(f"SELECT {consulta}".replace("@", f"'{ruta}'")).fetchall()

    assert leer("valor_peso", "sum(fob_usd) FROM @ WHERE anio = 2024") == [(1050.0,)]
    assert leer("variacion_12_meses", "variacion_fob FROM @ WHERE mes = 2") == [
        (pytest.approx(500 / 300 - 1),)
    ]
    assert leer("participacion", "sum(participacion) FROM @ GROUP BY anio, dimension") == [
        (pytest.approx(1),)
    ] * 16
    # Cátodos: 800 de 1.050; uvas: 220; litio: 30.
    assert leer(
        "concentracion",
        "hhi FROM @ WHERE anio = 2024 AND alcance = 'Total' AND dimension = 'producto'",
    ) == [(pytest.approx((800**2 + 220**2 + 30**2) / 1050**2),)]
    assert leer("nuevos_discontinuados", "estado, codigo, pais FROM @ ORDER BY ALL") == [
        ("discontinuado", "74031100", "A"), ("discontinuado", "84749090", "A"),
        ("nuevo", "08061010", "B"), ("nuevo", "28369130", "A"), ("nuevo", "74031100", "B"),
    ]  # fmt: skip
    assert leer("tablero_fob", "sector, producto, fob_usd FROM @ WHERE anio = 2024 ORDER BY ALL") == [
        ("Cobre", "Cobre refinado", 800.0), ("Sector", "Litio", 30.0),
        ("Sector", "Resto No minería", 0.0), ("Sector", "Uvas", 220.0),
    ]  # fmt: skip
    # Los mismos meses del año anterior suman lo exportado en ese año.
    assert leer(
        "tablero_fob",
        "sum(fob_mismos_meses_anio_anterior_usd) FILTER (anio = 2024) = "
        "sum(fob_usd) FILTER (anio = 2023) FROM @",
    ) == [(True,)]
    assert (tmp_path / "valor_peso.csv").exists()


def test_criterios_detienen_el_proceso(conexion, filas, parametros):
    # Un producto sin celda comparable baja la cobertura de no cobre de 80%.
    con = conexion([*filas, fila(2024, 2, "28369130", "A", 100, 10)])
    celdas.construir(con, 2024, resultados.ARCHIVO)
    with pytest.raises(celdas.ErrorCriterio, match="trimestre"):
        celdas.revisar_criterios(con, parametros)
