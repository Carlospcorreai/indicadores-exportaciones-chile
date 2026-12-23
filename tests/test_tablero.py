"""Pruebas del tablero: datos, cálculo en el navegador y series comparables."""

import csv
import json
import math
import shutil
import subprocess

import duckdb
import pytest

from expochile import cli, configuracion, informe, tablero
from expochile.indices import TODOS

PARAMETROS = configuracion.cargar()
DATOS = cli.INFORME / "datos"
TABLAS = ("tablero_fob", "tablero_sumas", "comparables", "cobre_mensual")
GRUPOS = {
    "Total": lambda p: True,
    "Total cobre": lambda p: p["sector"] == "Cobre",
    "No cobre": lambda p: p["sector"] != "Cobre",
    "No cobre sin litio": lambda p: p["sector"] != "Cobre" and p["nombre"] != "Litio",
    "Litio": lambda p: p["nombre"] == "Litio",
    "Cobre refinado": lambda p: p["nombre"] == "Cobre refinado",
    "Concentrados de cobre": lambda p: p["nombre"] == "Concentrados de cobre",
}


def leer(nombre):
    with duckdb.connect() as con:
        resultado = con.execute(f"FROM '{DATOS / nombre}.csv'")
        columnas = [c[0] for c in resultado.description]
        return [dict(zip(columnas, f, strict=True)) for f in resultado.fetchall()]


@pytest.fixture(scope="module")
def armado():
    datos = {n: leer(n) for n in TABLAS}
    config = tablero.cargar_comparables(cli.EXTERNAS)
    return tablero.armar(datos, PARAMETROS, config, "noviembre")


def test_el_valor_nominal_suma_el_total_publicado(armado):
    totales = {f["anio"]: f["fob_usd"] for f in leer("exportaciones") if f["grupo"] == "Total"}
    for i, anio in enumerate(armado["anios"]):
        suma = math.fsum(p["fob"][i] for p in armado["productos"])
        assert suma == pytest.approx(totales[anio] / 1e6, abs=0.01)


def test_las_comparables_del_banco_central_tienen_valor_parecido(armado):
    """Regla de config/externas.toml: hasta 10 puntos de distancia media en 2013-2025."""
    valores = {p["nombre"]: p["fob"] for p in armado["productos"]}
    base = armado["anios"].index(armado["base_externa"])
    comparadas = [c for c in armado["comparables"] if "Banco Central" in c["series"]]
    assert len(comparadas) == 12
    for c in comparadas:
        propio = [math.fsum(valores[n][i] for n in c["productos"]) for i in range(1, 14)]
        central = c["series"]["Banco Central"]["valor"][1:14]
        referencia = propio[base - 1]
        distancia = [abs(100 * p / referencia - v) for p, v in zip(propio, central, strict=True)]
        assert math.fsum(distancia) / 13 <= 10, c["nombre"]


def test_el_cobre_mensual_llega_completo(armado):
    c = armado["cobre"]
    assert (c["meses"][0], c["meses"][-1]) == ("ene 2012", "nov 2026")
    assert len(c["meses"]) == 179
    assert list(c["productos"]) == ["Cobre refinado", "Concentrados de cobre"]
    for columnas in c["productos"].values():
        assert set(columnas) == set(tablero.COBRE)
        assert all(len(v) == 179 for v in columnas.values())
    refinado = c["productos"]["Cobre refinado"]
    peor = min(range(179), key=lambda i: refinado["diferencia_con_todos"][i])
    assert (c["meses"][peor], refinado["registros_atipicos"][peor]) == ("sep 2013", 2)
    assert abs(refinado["diferencia"][peor]) < 0.02


def test_meses_distintos_entre_productos_detienen_el_tablero():
    datos = {n: leer(n) for n in TABLAS}
    datos["cobre_mensual"] = datos["cobre_mensual"][:-1]
    with pytest.raises(tablero.ErrorTablero, match="mismos meses"):
        tablero.armar(datos, PARAMETROS, [], "noviembre")


def test_un_producto_inexistente_detiene_el_tablero():
    datos = {n: leer(n) for n in TABLAS}
    with pytest.raises(tablero.ErrorTablero, match="Trufas"):
        tablero.armar(datos, PARAMETROS, [{"nombre": "X", "productos": ["Trufas"]}], "noviembre")
    with pytest.raises(tablero.ErrorTablero, match="no hay series"):
        tablero.armar(datos, PARAMETROS, [{"nombre": "X", "productos": ["Vinos"]}], "noviembre")


def test_la_pagina_no_permite_cerrar_el_bloque_de_datos():
    pagina = tablero.pagina({"nombre": "</script><b>"})
    assert pagina.count("</script>") == 2
    assert "<b>" not in pagina


def en_el_navegador(armado, grupos, tmp_path):
    """Serie de cada grupo y variante, a precios de 2012, con el programa del tablero."""
    (tmp_path / "datos.json").write_text(json.dumps(armado), encoding="utf-8")
    pedidos = [
        {"productos": [p["nombre"] for p in armado["productos"] if dentro(p)],
         "atipicos": variante == TODOS, "subindice": nombre, "variante": variante}
        for nombre, dentro in grupos.items() for variante in tablero.JUEGOS
    ]  # fmt: skip
    (tmp_path / "pedidos.json").write_text(json.dumps(pedidos), encoding="utf-8")
    programa = f"""
        const c = require({json.dumps(str(cli.INFORME / "tablero.js"))}), fs = require("fs");
        const D = JSON.parse(fs.readFileSync("datos.json")), P = JSON.parse(fs.readFileSync("pedidos.json"));
        console.log(JSON.stringify(P.map((x) => c.serie(D,
            D.productos.filter((p) => x.productos.includes(p.nombre)), x.atipicos, 2012))));
    """
    salida = subprocess.run(
        ["node", "-e", programa], cwd=tmp_path, capture_output=True, check=True, text=True
    )
    return {(p["subindice"], p["variante"]): s
            for p, s in zip(pedidos, json.loads(salida.stdout), strict=True)}  # fmt: skip


@pytest.mark.skipif(shutil.which("node") is None, reason="necesita node")
def test_el_navegador_reproduce_los_indices_publicados(armado, tmp_path):
    series = en_el_navegador(armado, GRUPOS, tmp_path)
    with (DATOS / "indices.csv").open(encoding="utf-8") as archivo:
        filas = [f for f in csv.DictReader(archivo) if (f["subindice"], f["variante"]) in series]
    assert len(filas) == 14 * len(series)
    for f in filas:
        s, i = series[f["subindice"], f["variante"]], int(f["anio"]) - 2012
        assert s["ivu"][i] == pytest.approx(float(f["ivu_encadenado"]), rel=1e-5)
        assert (int(f["anio"]) in s["marcados"]) == (f["marcado"] == "true")
        # Valor real por índice, igual al valor nominal.
        assert s["real"][i] * s["ivu"][i] / 100 == pytest.approx(s["nominal"][i])


@pytest.mark.skipif(shutil.which("node") is None, reason="necesita node")
def test_el_valor_deflactado_publicado_es_el_del_tablero(armado, tmp_path):
    """Los 75 productos y los tres grupos, con sus cortes, cambios parciales y avisos."""
    grupos = {n: GRUPOS[n] for n in ("Total", "Total cobre", "No cobre")}
    grupos |= {p["nombre"]: lambda q, n=p["nombre"]: q["nombre"] == n for p in armado["productos"]}
    series = en_el_navegador(armado, grupos, tmp_path)
    tabla = leer("valor_deflactado")
    assert len(tabla) == 15 * len(series) - 2  # un producto no se exportó en un año
    sumas = {(f["producto"], f["variante"], f["anio"]): [f[c] for c in tablero.SUMAS]
             for f in leer("tablero_sumas")}  # fmt: skip

    def holgura(f, desde):
        """El navegador recibe montos redondeados a US$ 100: hasta US$ 50 de error en cada suma."""
        usadas = (sumas.get((f["nombre"], f["variante"], a), []) for a in range(desde, f["anio"] + 1))
        return 1e-5 + 1.1 * math.fsum(50 / v / 2 for s in usadas for v in s)

    x = informe.Lector({"valor_deflactado": tabla}, PARAMETROS)
    for f in tabla:
        s, i = series[f["nombre"], f["variante"]], f["anio"] - 2012
        assert s["nominal"][i] == pytest.approx(f["fob_usd"] / 1e6, abs=0.01)
        if f["ivu"] is None:
            # El tablero parte siempre en 100; sin índice, la tabla deja el año vacío.
            assert s["ivu"][i] is None or i == 0
            continue
        margen = holgura(f, 2013)
        assert s["ivu"][i] == pytest.approx(f["ivu"], rel=margen)
        real = f["fob_deflactado_usd"] / 1e6
        assert s["real"][i] == pytest.approx(real, abs=margen * real + 2e-4 * 100 / f["ivu"])
        if f["anio"] == 2026:
            parcial = 1 + f["variacion_deflactada"]
            assert 1 + s["parcialReal"] == pytest.approx(parcial, rel=holgura(f, 2026) + 1e-4)
    for nombre in x.principales():
        dudas = [a for a in series[nombre, "principal"]["dudas"] if a <= 2025]
        assert x.avisos(nombre) == len(dudas), nombre


def test_las_tablas_del_tablero_se_publican():
    assert set(TABLAS) <= set(informe.CONSULTAS)
