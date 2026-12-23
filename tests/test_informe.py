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
