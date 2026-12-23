"""Pruebas del informe con las tablas publicadas en informe/datos."""

import copy
import csv
import hashlib
import re

import duckdb
import pytest

from expochile import cli, configuracion, graficos, informe, limpieza
from expochile.informe import ErrorInforme, Lector

PARAMETROS = configuracion.cargar()
CARPETA = cli.INFORME
TEXTO = (CARPETA / "informe.qmd").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def publicados():
    datos = {}
    with duckdb.connect() as con:
        for nombre in informe.CONSULTAS:
            resultado = con.execute(f"FROM '{CARPETA / 'datos' / nombre}.csv'")
            columnas = [c[0] for c in resultado.description]
            datos[nombre] = [dict(zip(columnas, f, strict=True)) for f in resultado.fetchall()]
    return datos


@pytest.fixture
def lector(publicados):
    return Lector(copy.deepcopy(publicados), PARAMETROS)


def test_huellas_de_las_tablas_publicadas():
    lineas = (CARPETA / "datos" / informe.SUMAS).read_text().splitlines()
    sumas = dict(reversed(linea.split("  ")) for linea in lineas)
    assert set(sumas) == {f"{n}.csv" for n in informe.CONSULTAS}
    for nombre, suma in sumas.items():
        contenido = (CARPETA / "datos" / nombre).read_bytes()
        assert hashlib.sha256(contenido).hexdigest() == suma


def test_formato_de_cifras():
    assert informe.mm(12_628_600_000) == "12.629"
    assert informe.numero(-1234.56) == "−1.234,6"
    assert informe.pct(-0.001) == "0%"
    assert informe.pct(0.868) == "87%"
    assert graficos.miles(-0.2) == "0"


def test_el_texto_corresponde_a_los_datos(lector):
    informe.revisar_lectura(lector)
    cifras = informe.variables(lector, PARAMETROS, "1 de enero de 2026")
    informe.revisar_texto(TEXTO, cifras, set(informe.cuadros(lector)))


def test_cifras_coinciden_con_las_tablas(lector):
    """Recalcula desde el CSV, sin usar el código del informe."""
    with (CARPETA / "datos" / "descomposicion.csv").open(encoding="utf-8") as archivo:
        filas = [f for f in csv.DictReader(archivo)
                 if int(f["anio"]) <= 2025 and f["variante"] == "principal"]  # fmt: skip
    datos = {}
    for subindice in ("Total cobre", "No cobre", "Total"):
        propias = [f for f in filas if f["subindice"] == subindice]
        datos[subindice] = {
            c: sum(float(f[c]) for f in propias) for c in ("variacion", "valor_unitario", "cantidad")
        }
    cifras = informe.variables(lector, PARAMETROS, "hoy")
    for clave, subindice in (("cobre", "Total cobre"), ("nocobre", "No cobre"), ("total", "Total")):
        d = datos[subindice]
        for corto, campo in (("var", "variacion"), ("vu", "valor_unitario"), ("q", "cantidad")):
            assert cifras[f"{clave}_{corto}"] == f"{d[campo] / 1e6:,.0f}".replace(",", ".")
        assert cifras[f"{clave}_vu_pct"] == f"{100 * d['valor_unitario'] / d['variacion']:.0f}%"


def test_un_cambio_de_resultado_detiene_el_informe(lector):
    for fila in lector.datos["variantes"]:
        if fila["subindice"] == "Total cobre" and fila["variante"] == "peso bruto":
            fila["misma_lectura"] = False
    with pytest.raises(ErrorInforme, match="en cobre domina el valor unitario"):
        informe.revisar_lectura(lector)


def test_los_registros_atipicos_y_los_demas_suman_lo_exportado(publicados):
    total = {f["anio"]: f["fob_usd"] for f in publicados["exportaciones"] if f["grupo"] == "Total"}
    for anio, fob in total.items():
        partes = [f["fob_usd"] for f in publicados["registros_atipicos"] if f["anio"] == anio]
        assert sum(partes) == pytest.approx(fob, abs=1)


def test_la_descomposicion_suma_la_variacion(publicados):
    partes = ("valor_unitario", "cantidad", "nuevos_discontinuados", "sin_celda_comparable",
              "registros_atipicos", "no_descomponible")  # fmt: skip
    for f in publicados["descomposicion"]:
        assert sum(f[p] for p in partes) == pytest.approx(f["variacion"], abs=1)
        assert f["fob_actual"] - f["fob_anterior"] == pytest.approx(f["variacion"], abs=1)


def test_el_documento_de_resultados_usa_los_mismos_cuadros(lector):
    documento = (cli.RAIZ / "docs" / "indices_2012_2026.md").read_text(encoding="utf-8")
    ausentes = [n for n, tabla in informe.cuadros(lector).items() if tabla.strip() not in documento]
    assert ausentes == []


def test_los_demas_cuadros_del_documento_corresponden_a_las_tablas(lector):
    """Los que no comparte con el informe. Se recalculan desde informe/datos."""
    x, mm, pct, numero = lector, informe.mm, informe.pct, informe.numero
    filas = []

    # Sección 3: productos con mayor efecto cantidad.
    efectos = {}
    for f in x.datos["categorias"]:
        if (f["grupo"], f["anio"] <= 2025) == ("No cobre", True):
            q, vu = efectos.get(f["categoria"], (0.0, 0.0))
            efectos[f["categoria"]] = q + f["cantidad"], vu + f["valor_unitario"]
    propios = [(c, *e) for c, e in efectos.items() if not c.startswith("Resto")]
    mayores = sorted(propios, key=lambda p: -abs(p[1]))[:6]
    filas += [[c, mm(q), mm(vu)] for c, q, vu in mayores]

    # Sección 4: índice de no cobre en 2025 según el cálculo.
    nombres = ["Fisher encadenado, principal", "Törnqvist encadenado",
               "Montgomery–Vartia encadenado, coherente con la descomposición en dólares",
               "Fisher directo, 2012 contra 2025", "Fisher encadenado, sin celdas atípicas",
               "Fisher encadenado, sin oro"]  # fmt: skip
    sin_oro = 100 * x.sin_producto("No cobre", "Oro")["ivu"]
    filas += [[n, numero(i)] for n, i in zip(nombres, [*x.ivu_no_cobre(), sin_oro], strict=True)]

    # Sección 7.1: cambio acumulado desde 2013, propio y del Banco Central.
    central = {(f["comparable"], f["medida"], f["anio"]): f["valor"]
               for f in x.datos["comparables"] if f["fuente"] == "Banco Central"}  # fmt: skip
    for nombre, subindice, comparable in (
        ("Cobre refinado", "Cobre refinado", "Cobre refinado"),
        ("Concentrados", "Concentrados de cobre", "Concentrados de cobre"),
        ("Cobre", "Total cobre", "Cobre"),
        ("Total de bienes", "Total", "Total de bienes"),
    ):
        inicio, fin = (x.indice(subindice, a) for a in (2013, 2025))
        precio, valor = (
            central[comparable, m, 2025] / central[comparable, m, 2013] for m in ("precio", "valor")
        )
        cambios = [fin["ivu_encadenado"] / inicio["ivu_encadenado"], precio,
                   fin["cantidad_encadenada"] / inicio["cantidad_encadenada"], valor / precio]  # fmt: skip
        filas.append([nombre, *(pct(c - 1) for c in cambios)])

    # Sección 7.2: cobre mes a mes.
    cifras = informe.variables_cobre(x)
    filas += [
        [nombre, cifras[f"{c}_dif_media"], f"{cifras[f'{c}_dif_meses']} de {cifras['cobre_meses']}",
         cifras[f"{c}_con_causa"]]
        for nombre, c in (("Cobre refinado", "refinado"), ("Concentrados", "concentrados"))
    ]  # fmt: skip

    documento = (cli.RAIZ / "docs" / "indices_2012_2026.md").read_text(encoding="utf-8")
    lineas = set(documento.splitlines())
    esperadas = ["| " + " | ".join(f) + " |" for f in filas]
    assert [e for e in esperadas if e not in lineas] == []


def test_enumerar():
    assert informe.enumerar(["2018"]) == "2018"
    assert informe.enumerar(["a", "b"]) == "a y b"
    assert informe.enumerar(["a", "b", "c"]) == "a, b y c"


def test_una_cifra_inexistente_detiene_el_informe():
    with pytest.raises(ErrorInforme, match="inventada"):
        informe.revisar_texto("{{< var inventada >}}", {}, set())
    with pytest.raises(ErrorInforme, match="otro"):
        informe.revisar_texto("{{< include _cuadros/otro.md >}} ![](graficos/x.svg)", {}, set())


def test_falta_una_tabla(tmp_path):
    with pytest.raises(ErrorInforme, match="Falta resumen_anual"):
        informe.publicar_datos(tmp_path, tmp_path / "datos")


def test_graficos_identicos_en_dos_corridas(lector, tmp_path):
    datos = lector.datos | {"categorias_acumuladas": lector.categorias()}
    primera = [r.read_bytes() for r in graficos.dibujar(datos, tmp_path / "a")]
    segunda = [r.read_bytes() for r in graficos.dibujar(datos, tmp_path / "b")]
    assert primera == segunda
    assert len(primera) == 2 * len(graficos.GRAFICOS)


def test_cada_grafico_tiene_texto_alternativo():
    imagenes = re.findall(r"!\[([^\]]*)\]\(graficos/(\w+)\.svg\)", TEXTO)
    assert len(imagenes) == 2 * len(graficos.GRAFICOS)
    assert all(len(alternativo) > 40 for alternativo, _ in imagenes)


def test_diccionario_describe_todas_las_columnas(publicados):
    diccionario = (cli.RAIZ / "docs" / "diccionario_datos.md").read_text(encoding="utf-8")
    base, tablas = diccionario.split("## 2.")
    for columna in ["anio", "mes", *limpieza.CODIGOS, *limpieza.MEDIDAS]:
        assert f"| `{columna}` |" in base
    for nombre, filas in publicados.items():
        seccion = tablas.split(f"### `{nombre}.csv`")[1].split("###")[0]
        assert {c for c in filas[0] if f"`{c}`" not in seccion} == set()
