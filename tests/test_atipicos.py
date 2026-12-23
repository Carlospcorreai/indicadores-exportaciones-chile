"""Pruebas de la regla de registros atípicos (METODOLOGIA_IVU.md, sección 7)."""

import math

import pytest
from conftest import fila

from expochile import atipicos

UVA = "08061010"


def marcas(con):
    return dict(con.execute("SELECT pais, atipico FROM exportaciones").fetchall())


def normales(n=30, anio=2024, mes=1, codigo=UVA, precio=lambda i: 1.0, **otros):
    return [fila(anio, mes, codigo, f"n{i}", 100 * precio(i), 100, **otros) for i in range(n)]


def test_producto_homogeneo_admite_hasta_el_doble_y_la_mitad(conexion):
    con = conexion([
        *normales(),
        fila(2024, 1, UVA, "alto", 199, 100), fila(2024, 1, UVA, "muy alto", 201, 100),
        fila(2024, 1, UVA, "bajo", 51, 100), fila(2024, 1, UVA, "muy bajo", 49, 100),
    ], marcar=True)  # fmt: skip
    m = marcas(con)
    assert {p for p, motivo in m.items() if motivo} == {"muy alto", "muy bajo"}
    assert m["muy alto"] == "valor unitario"


def test_producto_disperso_usa_las_vallas_y_nunca_mas_de_100_veces(conexion):
    # Precios entre e^0 y e^2,9: el rango intercuartílico es cercano a 1,5.
    disperso = normales(30, precio=lambda i: math.exp(i / 10))
    con = conexion([
        *disperso,
        fila(2024, 1, UVA, "x20", 100 * math.exp(1.45) * 20, 100),
        fila(2024, 1, UVA, "x99", 100 * math.exp(1.45) * 90, 100),
        fila(2024, 1, UVA, "x150", 100 * math.exp(1.45) * 150, 100),
    ], marcar=True)  # fmt: skip
    q1, mediana, q3 = con.execute("SELECT q1, mediana, q3 FROM limites").fetchall()[0]
    assert q3 + 3 * (q3 - q1) > mediana + math.log(100)
    assert {p for p, motivo in marcas(con).items() if motivo} == {"x150"}


def test_referencia_del_grupo_mas_corto_con_20_registros(conexion):
    con = conexion([
        *normales(20, mes=1),
        *normales(19, mes=2), *normales(1, mes=4),
        *normales(19, anio=2023, mes=5), *normales(1, anio=2023, mes=12),
        *normales(1, anio=2022, mes=1),
        *normales(19, codigo="28369130"),
    ], marcar=True)  # fmt: skip
    niveles = con.execute(
        "SELECT codigo, anio, mes, nivel, registros FROM limites ORDER BY ALL"
    ).fetchall()
    assert niveles == [
        (UVA, 2022, 1, "serie", 61),
        (UVA, 2023, 5, "año", 20), (UVA, 2023, 12, "año", 20),
        (UVA, 2024, 1, "mes", 20), (UVA, 2024, 2, "trimestre", 39), (UVA, 2024, 4, "año", 40),
        ("28369130", 2024, 1, None, 19),
    ]  # fmt: skip


def test_pocos_registros_no_se_comparan_con_otros_productos(conexion):
    con = conexion([
        *normales(), fila(2024, 1, "28369130", "raro", 1e6, 1),
        fila(2024, 1, "28369130", "imposible", 100, 100, peso_bruto=1),
    ], marcar=True)  # fmt: skip
    m = marcas(con)
    assert m["raro"] is None
    # El peso imposible no necesita referencia.
    assert m["imposible"] == "neto mayor que el bruto"


def test_ajuste_que_aleja_y_ajuste_que_acerca(conexion):
    con = conexion([
        *normales(precio=lambda i: math.exp(i / 10)),
        # 25 veces el original, y dentro de las vallas de un producto disperso.
        fila(2024, 1, UVA, "aleja", 100 * math.exp(1.45) * 25, 100,
             fob_original=100 * math.exp(1.45)),
        fila(2024, 1, UVA, "acerca", 100 * math.exp(1.45), 100,
             fob_original=100 * math.exp(1.45) / 25),
        fila(2024, 1, UVA, "ajuste menor", 100 * math.exp(1.45) * 15, 100,
             fob_original=100 * math.exp(1.45)),
    ], marcar=True)  # fmt: skip
    m = marcas(con)
    assert (m["aleja"], m["acerca"], m["ajuste menor"]) == ("ajuste de valor", None, None)


def test_unidades_equivalentes_comparten_referencia_y_las_demas_no(conexion):
    con = conexion([
        *normales(20),
        # 100 toneladas netas por 100 dólares: mil veces más barato.
        fila(2024, 1, UVA, "toneladas", 100, 100, "4", peso_bruto=100_000),
        fila(2024, 1, UVA, "toneladas bien", 100_000, 100, "4", peso_bruto=100_000),
        fila(2024, 1, UVA, "cajas", 100_000, 1, "10"),
    ], marcar=True)  # fmt: skip
    m = marcas(con)
    assert m["toneladas"] == "valor unitario"
    assert m["toneladas bien"] is None
    assert m["cajas"] is None


def test_lo_que_no_se_evalua(conexion):
    raros = [
        fila(2024, 1, "84749090", "maquinaria", 1e9, 1),
        fila(2024, 1, UVA, "servicio", 1e9, 1, tipo_operacion="202"),
        fila(2024, 1, UVA, "sin cantidad", 1e9, None, peso_bruto=1),
        fila(2024, 1, UVA, "negativo", -5, 100),
        fila(2024, 1, None, "sin código", 1e9, 1),
    ]
    con = conexion([*normales(), *normales(codigo="84749090"), *raros], marcar=True)
    m = marcas(con)
    assert {m[f["pais"]] for f in raros} == {None}


def test_sin_limites_no_se_marca_nada(conexion):
    con = conexion([*normales(), fila(2024, 1, UVA, "x1000", 100, 0.1)])
    assert set(marcas(con).values()) == {None}


def test_el_resumen_reparte_todo_el_valor(conexion, tmp_path):
    datos = [
        *normales(30),
        fila(2024, 1, UVA, "original", 100_000, 100, fob_original=100),
        fila(2024, 1, UVA, "bruto", 100, 0.1, peso_bruto=100),
        fila(2024, 1, UVA, "nada", 100, 10_000, peso_bruto=10_000),
        fila(2024, 1, UVA, "imposible", 100, 1000, peso_bruto=1),
        fila(2024, 1, "28369130", "pocos", 7, 1),
        fila(2024, 1, "00250000", "servicio", 9, None, tipo_operacion="202"),
    ]
    con = conexion(datos, marcar=True)
    atipicos.resumir(con, tmp_path, tmp_path / "atipicos.md")
    filas = con.execute(
        "SELECT resultado, lado, dato_alternativo, registros, fob_usd FROM r_registros_atipicos"
    ).fetchall()
    assert sorted(filas) == [
        ("ajuste de valor", "sobre la mediana", "valor original", 1, 100_000),
        ("dentro de los límites", "", "", 30, 3000),
        ("menos registros que el mínimo", "", "", 1, 7),
        ("neto mayor que el bruto", "bajo la mediana", "ninguno", 1, 100),
        ("no evaluable", "", "", 1, 9),
        ("valor unitario", "bajo la mediana", "ninguno", 1, 100),
        ("valor unitario", "sobre la mediana", "peso bruto", 1, 100),
    ]
    assert sum(f[-1] for f in filas) == sum(f["fob"] for f in datos)
    codigos = con.execute("SELECT * EXCLUDE categoria FROM r_atipicos_codigos").fetchall()
    assert codigos == [(UVA, 34, 103_300, 4, 100_300)]
    # Precio idéntico en todos los registros: el límite es 2 veces la mediana. El litio
    # tiene un solo registro y no se detecta.
    deteccion = con.execute(
        "SELECT factor, valor_si_se_multiplica, valor_si_se_divide FROM r_atipicos_deteccion "
        "WHERE grupo = 'Total' ORDER BY factor"
    ).fetchall()
    parte = pytest.approx(3000 / 3007)
    assert deteccion[0] == (2, 0, 0)
    assert deteccion[1:] == [(f, parte, parte) for f in (3, 5, 10, 20, 100, 1000)]
    assert "| valor unitario | sobre la mediana | peso bruto | 1 |" in (
        tmp_path / "atipicos.md"
    ).read_text(encoding="utf-8")
