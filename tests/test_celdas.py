import pytest
from conftest import fila

from expochile import celdas


def estados(con, anio=2024):
    celdas.construir(con, anio, "SELECT * FROM exportaciones")
    return {
        (c, p, m): (estado, motivo)
        for c, p, m, estado, motivo in con.execute(
            "SELECT codigo, pais, periodo, estado, motivo FROM celdas"
        ).fetchall()
    }


def test_estados_de_las_celdas(conexion):
    con = conexion([
        fila(2023, 1, "08061010", "A", 10, 5), fila(2024, 1, "08061010", "A", 12, 5),
        fila(2023, 2, "08061010", "A", 10, 5), fila(2024, 3, "08061010", "A", 10, 5),
        fila(2024, 1, "28369130", "A", 10, 5),
        fila(2023, 1, "84749090", "A", 10, 5), fila(2024, 1, "84749090", "A", 10, 5),
        fila(2023, 1, "22042168", "A", 10, 5), fila(2024, 1, "22042168", "A", -1, 5),
        fila(2024, 1, "00250000", "A", 10, None, tipo_operacion="202"),
    ])  # fmt: skip
    assert estados(con) == {
        ("08061010", "A", 1): ("pareada", None),
        ("08061010", "A", 2): ("sin celda comparable", None),
        ("08061010", "A", 3): ("sin celda comparable", None),
        ("28369130", "A", 1): ("nuevo o discontinuado", None),
        ("84749090", "A", 1): ("no descomponible", "grupo C"),
        ("22042168", "A", 1): ("no descomponible", "valor no positivo"),
        ("00250000", "A", 1): ("no descomponible", "servicio"),
    }


@pytest.mark.parametrize(
    "unidades",
    [("6", "10"), ("10", "6")],
    ids=["cambia_a_unidades", "cambia_a_kilos"],
)
def test_cambio_de_unidad_queda_fuera(conexion, unidades):
    con = conexion([
        fila(2023, 1, "08061010", "A", 10, 5, unidades[0]),
        fila(2024, 1, "08061010", "A", 12, 5, unidades[1]),
    ])  # fmt: skip
    assert estados(con)["08061010", "A", 1] == ("no descomponible", "unidades distintas")


def test_mezcla_de_unidades_no_usa_el_peso_bruto(conexion):
    con = conexion([
        fila(2023, 1, "08061010", "A", 10, 5),
        fila(2024, 1, "08061010", "A", 12, 5),
        fila(2024, 1, "08061010", "A", 12, 5, "10", aduana="1"),
    ])  # fmt: skip
    assert estados(con)["08061010", "A", 1] == ("no descomponible", "unidades distintas")


def test_conversion_exacta_de_toneladas_netas(conexion):
    con = conexion([
        fila(2023, 1, "08061010", "A", 100, 2, "4"),
        fila(2024, 1, "08061010", "A", 100, 2000, "6"),
    ])  # fmt: skip
    assert estados(con)["08061010", "A", 1] == ("pareada", None)
    assert con.execute("SELECT q0, q1 FROM celdas").fetchall() == [(2000.0, 2000.0)]


def test_peso_bruto_solo_reemplaza_una_cantidad_ausente(conexion):
    con = conexion([
        fila(2023, 1, "08061010", "A", 100, 9, peso_bruto=10),
        fila(2024, 1, "08061010", "A", 100, None, peso_bruto=20),
    ])  # fmt: skip
    assert estados(con)["08061010", "A", 1] == ("pareada", None)
    assert con.execute("SELECT q0, q1, usa_peso_bruto FROM celdas").fetchall() == [
        (10.0, 20.0, True)
    ]


def test_catodos_sin_separar_por_pais(conexion):
    con = conexion([
        fila(2023, 1, "74031100", "A", 10, 5), fila(2024, 1, "74031100", "B", 12, 5),
        fila(2023, 1, "26030000", "A", 10, 5), fila(2024, 1, "26030000", "B", 12, 5),
    ])  # fmt: skip
    resultado = estados(con)
    assert resultado["74031100", "TODOS", 1] == ("pareada", None)
    assert resultado["26030000", "A", 1][0] == "sin celda comparable"


def test_cada_dolar_queda_en_un_solo_estado(conexion):
    filas = [
        fila(a, m, c, p, 10.5 * m + a % 7, m)
        for a in (2023, 2024) for m in (1, 2) for p in ("A", "B")
        for c in ("08061010", "84749090", "74031100")
    ]  # fmt: skip
    con = conexion(filas[:-3])
    estados(con)
    v0, v1 = con.execute("SELECT sum(v0), sum(v1) FROM celdas").fetchall()[0]
    assert v0 == pytest.approx(sum(f["fob"] for f in filas[:-3] if f["anio"] == 2023))
    assert v1 == pytest.approx(sum(f["fob"] for f in filas[:-3] if f["anio"] == 2024))


def test_homogeneidad_y_atipicos(conexion):
    filas = []
    for pais in range(30):
        # Relativos entre 0,98 y 1,03, salvo el último país, que se multiplica por 10.
        precio = 10 if pais == 29 else 1 + (pais % 6 - 2) / 100
        for aduana in ("1", "2"):
            filas += [
                fila(2023, 1, "08061010", str(pais), 100, 100, aduana=aduana),
                fila(2024, 1, "08061010", str(pais), 100 * precio, 100, aduana=aduana),
                # Dispersión alta dentro de la celda: 1 y 9 dólares por kilo.
                fila(2023, 1, "22042168", str(pais), 100 if aduana == "1" else 900, 100,
                     aduana=aduana),
                fila(2024, 1, "22042168", str(pais), 100 if aduana == "1" else 900, 100,
                     aduana=aduana),
            ]  # fmt: skip
    con = conexion(filas)
    estados(con)
    grupos = con.execute(
        "SELECT DISTINCT codigo, homogeneidad FROM celdas_clasificadas ORDER BY 1"
    ).fetchall()
    assert grupos == [("08061010", "A"), ("22042168", "B")]
    marcados = con.execute("SELECT codigo, pais FROM celdas_clasificadas WHERE atipico").fetchall()
    assert marcados == [("08061010", "29")]
