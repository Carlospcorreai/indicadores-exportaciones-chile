"""Familias arancelarias, cobertura, registros inverosímiles y conciliación."""

import pytest
from conftest import fila

from expochile import base, celdas, cobertura, conciliacion, familias

TODAS = "SELECT * FROM exportaciones"


def test_agrupar_une_codigos_en_ambas_direcciones():
    pares = [("a", "a"), ("b", "x"), ("b", "y"), ("c", "z"), ("d", "z"), ("e", "y"), ("f", "g")]
    assert familias.agrupar(pares) == [
        (["a"], ["a"]), (["b", "e"], ["x", "y"]), (["c", "d"], ["z"]), (["f"], ["g"]),
    ]  # fmt: skip


def cambio(precio=1.0):
    """Vino que se divide en dos códigos, litio renumerado y cátodos sin cambio."""
    datos = []
    for aduana, factor in (("1", 1.0), ("2", precio)):
        datos += [
            fila(2021, 1, "22042100", "A", 100 * factor, 10, aduana=aduana),
            fila(2022, 1, "22042168", "A", 60 * factor, 6, aduana=aduana),
            fila(2022, 1, "22042169", "A", 40 * factor, 4, aduana=aduana),
            fila(2021, 1, "28369120", "A", 50, 5, aduana=aduana),
            fila(2022, 1, "28369130", "A", 80, 5, aduana=aduana),
            fila(2021, 1, "74031100", "A", 70, 7, aduana=aduana),
            fila(2022, 1, "74031100", "A", 90, 9, aduana=aduana),
        ]
    return datos


def leer(con):
    return {
        c: tuple(resto)
        for c, *resto in con.execute(
            "SELECT codigo, estado, motivo, v0, v1 FROM celdas_clasificadas"
        ).fetchall()
    }


def test_familias_comparables_conservan_el_valor(conexion):
    con = conexion(cambio())
    celdas.construir(con, 2022, TODAS)
    assert leer(con) == {
        "22042168": ("pareada", None, 200, 200),
        "28369130": ("pareada", None, 100, 160),
        "74031100": ("pareada", None, 140, 180),
    }


def test_las_familias_solo_se_usan_en_su_eslabon(conexion):
    con = conexion([f | {"anio": f["anio"] + 1} for f in cambio()])
    celdas.construir(con, 2023, TODAS)
    assert {"22042100", "22042168", "22042169"} <= set(leer(con))


TODOS_LOS_TIPOS = ["1 a n", "n a 1", "n a n"]


def test_familia_que_solo_se_divide_entra_como_un_codigo(conexion):
    con = conexion(cambio(precio=30))
    celdas.construir(con, 2022, TODAS)
    assert leer(con)["22042168"][0] == "pareada"
    grupos = dict(con.execute("SELECT codigo, homogeneidad FROM celdas_clasificadas").fetchall())
    assert grupos["22042168"] == "B"
    # Si se exige el grupo A a todos los tipos, queda fuera.
    celdas.fijar_familias_con_prueba(con, TODOS_LOS_TIPOS)
    celdas.construir(con, 2022, TODAS)
    assert leer(con)["22042168"][:2] == ("no descomponible", "familia heterogénea")
    # Un código renumerado se enlaza sin esa prueba.
    assert leer(con)["28369130"][0] == "pareada"


def test_familia_n_a_n_heterogenea_queda_fuera(conexion):
    con = conexion(cambio(precio=30))
    con.execute("UPDATE familias SET tipo = 'n a n' WHERE familia = '22042168'")
    celdas.construir(con, 2022, TODAS)
    assert leer(con)["22042168"][:2] == ("no descomponible", "familia heterogénea")


def test_familia_con_unidades_distintas_queda_fuera(conexion):
    filas = [f | ({"unidad": "10"} if f["codigo"] == "22042169" else {}) for f in cambio()]
    con = conexion(filas)
    celdas.fijar_familias_con_prueba(con, [])
    celdas.construir(con, 2022, TODAS)
    # La mezcla está en la misma celda, así que basta la regla de unidad por celda.
    assert leer(con)["22042168"][:2] == ("no descomponible", "unidades distintas")
    otra = [f | ({"pais": "B"} if f["codigo"] == "22042169" else {}) for f in filas]
    con = conexion([*otra, fila(2021, 1, "22042100", "B", 10, 1)])
    celdas.fijar_familias_con_prueba(con, [])
    celdas.construir(con, 2022, TODAS)
    motivos = con.execute("SELECT DISTINCT motivo FROM celdas WHERE codigo = '22042168'").fetchall()
    assert ("familia con unidades distintas",) in motivos


def test_cobertura_no_pierde_valor(conexion, parametros):
    con = conexion(cambio(precio=30))
    celdas.preparar(con, parametros, [])
    medidas = {(f[0], f[2]): f for f in cobertura.medir(con, parametros, 2022)}
    for escenario in (cobertura.VIGENTE, cobertura.ALTERNATIVA):
        assert medidas[escenario, "Total"][4:6] == (3340, 3440)
    # Vino: 3.100 en cada año. Litio: 100 y 160.
    esperado = pytest.approx((100 / 3200, 160 / 3260))
    assert medidas[cobertura.ALTERNATIVA, "No cobre"][6:8] == esperado
    assert medidas[cobertura.VIGENTE, "No cobre"][6:8] == pytest.approx((1, 1))
    tratamiento = {f[1]: (f[3], f[4], f[7]) for f in cobertura.medir_familias(con)}
    assert tratamiento["22042168"] == ("22042100", "22042168 22042169", "comparable")
    assert tratamiento["28369130"] == ("28369120", "28369130", "comparable")


def test_trimestre_solo_en_no_cobre_y_en_su_eslabon(conexion):
    con = conexion([
        fila(2012, 1, "08061010", "A", 10, 1), fila(2013, 2, "08061010", "A", 10, 1),
        fila(2012, 1, "26030000", "A", 10, 1), fila(2013, 2, "26030000", "A", 10, 1),
    ])  # fmt: skip
    celdas.construir(con, 2013, TODAS)
    estados = con.execute("SELECT codigo, estado FROM celdas ORDER BY ALL").fetchall()
    assert estados == [
        ("08061010", "pareada"),
        ("26030000", "sin celda comparable"), ("26030000", "sin celda comparable"),
    ]  # fmt: skip


def test_anio_incompleto_usa_los_mismos_meses(conexion):
    con = conexion([
        fila(2025, 1, "08061010", "A", 10, 1), fila(2025, 12, "08061010", "A", 99, 1),
        fila(2025, 12, "28369130", "A", 99, 1), fila(2026, 1, "08061010", "A", 12, 1),
    ])  # fmt: skip
    celdas.construir(con, 2026, TODAS)
    assert con.execute("SELECT sum(v0), sum(v1) FROM celdas").fetchall() == [(10, 12)]
    assert con.execute(base.leer_sql("nuevos_discontinuados")).fetchall() == []
    variacion = [
        f[6] for f in con.execute(base.leer_sql("resumen_anual")).fetchall()
        if f[0] == 2026 and f[2] == "Total"
    ]  # fmt: skip
    assert variacion == [pytest.approx(0.2)]


def test_c_sube_hasta_cumplir_el_maximo(conexion, parametros):
    filas = []
    for pais in range(30):
        # Tres de 30 países, 10% del valor, se alejan unas 5,5 veces la distancia.
        precio = 1.55 if pais >= 27 else 1 + (pais % 6 - 2) / 100
        filas += [
            fila(2023, 1, "08061010", str(pais), 100, 100),
            fila(2024, 1, "08061010", str(pais), 100 * precio, 100),
        ]
    con = conexion(filas)
    celdas.construir(con, 2024, TODAS)
    assert con.execute("SELECT count(*) FROM celdas_clasificadas WHERE atipico").fetchall() == [
        (3,)
    ]
    assert celdas.ajustar_c(con, parametros) == 6
    assert con.execute("SELECT count(*) FROM celdas_clasificadas WHERE atipico").fetchall() == [
        (0,)
    ]


def test_registros_inverosimiles(conexion, parametros):
    normales = [fila(2024, m, "08061010", "A", 1e6, 1e6) for m in range(1, 8)]
    con = conexion([
        *normales,
        fila(2024, 8, "08061010", "A", 50e6, 1e6, fob_original=0.5e6),  # marcado
        fila(2024, 9, "08061010", "A", 50e6, 1e6),  # sin ajuste: a revisión
        fila(2024, 10, "08061010", "A", 19e6, 1e5, fob_original=1e5),  # bajo el mínimo
        fila(2024, 11, "08061010", "A", 50e6, 1e7, fob_original=1e6),  # valor unitario normal
    ])  # fmt: skip
    for nombre, valor in parametros["registros_inverosimiles"].items():
        celdas.fijar(con, nombre, valor)
    lista = con.execute(
        f"SELECT mes, marcado FROM ({base.leer_sql('inverosimiles').rstrip().rstrip(';')})"
    ).fetchall()
    assert sorted(lista) == [(8, True), (9, False)]
    totales = con.execute(base.leer_sql("totales_sin_inverosimiles")).fetchall()
    assert totales == [
        (2024, "No cobre", 176e6, 1, 50e6, 126e6), (2024, "Total", 176e6, 1, 50e6, 126e6),
    ]  # fmt: skip


def test_conciliacion_clasifica_cada_codigo(conexion):
    con = conexion([
        fila(2024, 1, "08061010", "A", 100, 10, modalidad_venta="2"),
        fila(2024, 1, "28369130", "A", 100, 10, modalidad_venta="1"),
        fila(2024, 1, "26030000", "A", 100, 10, modalidad_venta="2"),
        fila(2024, 1, None, "A", 5, 1),
    ])  # fmt: skip
    con.execute(
        "CREATE OR REPLACE TABLE oficial_codigo (medida VARCHAR, frecuencia VARCHAR, "
        "anio INTEGER, concepto VARCHAR, valor DOUBLE)"
    )
    oficial = {"08061010": (90, 10), "28369130": (90, 10), "26030000": (90, 12), "99999999": (5, 1)}
    for codigo, (monto, peso) in oficial.items():
        con.execute(
            "INSERT INTO oficial_codigo VALUES ('monto', 'anual', 2024, $1, $2), "
            "('peso', 'anual', 2024, $1, $3)",
            [codigo, monto, peso],
        )
    con.execute(conciliacion.DIFERENCIAS)
    filas = con.execute("SELECT codigo, diferencia, causa FROM conciliacion ORDER BY 1").fetchall()
    assert filas == [
        ("", 5, "Código especial o vacío"),
        ("08061010", 10, "Mismo peso, precio por definir"),
        ("26030000", 10, "Cambia también el peso"),
        ("28369130", 10, "Mismo peso, otra modalidad"),
        ("99999999", -5, "Código especial o vacío"),
    ]
