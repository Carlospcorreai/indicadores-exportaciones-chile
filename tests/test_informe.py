"""Pruebas del informe con las tablas publicadas en informe/datos."""

import copy
import csv
import hashlib
import re

import duckdb
import pytest

from expochile import cli, concentrados, configuracion, graficos, informe, limpieza
from expochile.indices import TODOS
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
    datos = copy.deepcopy(publicados) | concentrados.leer_tablas(cli.CONTRASTE)
    return Lector(datos, PARAMETROS)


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


def test_el_valor_deflactado_es_el_fob_dividido_por_su_indice(publicados, lector):
    """Recalcula la tabla con las otras tablas publicadas y revisa las cifras del texto."""
    exportado = {("Total cobre" if f["grupo"] == "Cobre" else f["grupo"], f["anio"]): f
                 for f in publicados["exportaciones"]}  # fmt: skip
    exportado |= {(f["producto"], f["anio"]): f for f in publicados["tablero_fob"]}
    indices = {(f["variante"], f["subindice"], f["anio"]): f["ivu_encadenado"]
               for f in publicados["indices"]}  # fmt: skip
    tabla = {(f["variante"], f["nombre"], f["anio"]): f for f in publicados["valor_deflactado"]}
    assert len(tabla) == len(publicados["valor_deflactado"])
    assert {n for _, n, _ in tabla} == {n for n, _ in exportado}
    comparados = 0
    for (variante, nombre, anio), f in tabla.items():
        fob = exportado[nombre, anio]
        assert f["fob_usd"] == pytest.approx(fob["fob_usd"], abs=0.02)
        if (variante, nombre, anio) in indices:
            assert f["ivu"] == pytest.approx(indices[variante, nombre, anio], abs=2e-6)
            comparados += 1
        if f["ivu"] is None:
            assert f["fob_deflactado_usd"] is None and f["variacion_deflactada"] is None
            continue
        assert f["fob_deflactado_usd"] == pytest.approx(f["fob_usd"] / f["ivu"] * 100, abs=0.02)
        if anio == 2012:
            assert (f["ivu"], f["fob_deflactado_usd"]) == (100, f["fob_usd"])
            continue
        # El último año, incompleto, se compara con los mismos meses del anterior.
        previo = fob["fob_mismos_meses_anio_anterior_usd"]
        cambio = f["ivu"] / tabla[variante, nombre, anio - 1]["ivu"]
        assert f["variacion_fob"] == pytest.approx(f["fob_usd"] / previo - 1, abs=2e-6)
        real = f["fob_usd"] / previo / cambio - 1
        assert f["variacion_deflactada"] == pytest.approx(real, abs=1e-5 * (1 + abs(real)))
    # Total, cobre, no cobre y los cuatro productos que tienen índice propio publicado.
    assert comparados == 7 * 14 * 2

    cifras = informe.variables(lector, PARAMETROS, "hoy")
    for clave, nombre in (("cobre", "Total cobre"), ("nocobre", "No cobre"), ("total", "Total")):
        fob = exportado[nombre, 2025]["fob_usd"] / exportado[nombre, 2012]["fob_usd"]
        principal, todos = (indices[v, nombre, 2025] / 100
                            for v in ("principal", "con todos los registros"))  # fmt: skip
        for cifra, razon in (("cambio_fob", fob), ("cambio_deflactado", fob / principal),
                             ("deflactado_todos", fob / todos)):  # fmt: skip
            esperada = f"{100 * (razon - 1):.0f}%".replace("-", "−")
            assert cifras[f"{clave}_{cifra}"] == esperada


def test_un_cambio_de_resultado_detiene_el_informe(lector):
    for fila in lector.datos["variantes"]:
        if fila["subindice"] == "Total cobre" and fila["variante"] == "peso bruto":
            fila["misma_lectura"] = False
    with pytest.raises(ErrorInforme, match="en cobre domina el valor unitario"):
        informe.revisar_lectura(lector)


def test_un_contraste_de_otros_datos_detiene_el_informe(lector):
    informe.revisar_contraste(lector)
    lector.indice("Concentrados de cobre", 2020)["ivu_encadenado"] += 0.01
    with pytest.raises(ErrorInforme, match="make concentrados"):
        informe.revisar_contraste(lector)


def test_un_contraste_sin_el_ultimo_anio_detiene_el_informe(lector):
    lector.datos["contraste_concentrados"].pop()
    with pytest.raises(ErrorInforme, match="make concentrados"):
        informe.revisar_contraste(lector)


def test_un_anio_sin_dato_de_cochilco_detiene_el_informe(lector):
    filas = lector.datos["contraste_cochilco"]
    lector.datos["contraste_cochilco"] = [f for f in filas if f["anio"] not in (2012, 2020)]
    with pytest.raises(ErrorInforme, match="cobre fino de 2012 y 2020"):
        informe.revisar_contraste(lector)


def test_un_banco_central_mas_cerca_del_cobre_fino_detiene_el_informe(lector):
    ultimo = lector.datos["contraste_banco_central"][-1]
    ultimo["cantidad_t"] = 3_300_000
    with pytest.raises(ErrorInforme, match="se alejan del cobre fino"):
        informe.revisar_lectura(lector)


def test_el_parrafo_de_los_concentrados_corresponde_al_contraste(lector):
    """Recalcula desde los CSV, sin usar el código del informe."""

    def leer(nombre):
        with (cli.CONTRASTE / f"{nombre}.csv").open(encoding="utf-8") as archivo:
            return list(csv.DictReader(archivo))

    def pct(valor):
        return f"{100 * valor:.0f}%"

    reparto = [f for f in leer("reparto") if f["hasta"] == "2025"]
    anual = {f["anio"]: f for f in leer("concentrados")}
    antes, ahora = anual["2013"], anual["2025"]
    minimo, maximo = {}, {}
    for parte in ("peso", "precio_definitivo", "ley", "sin_causa"):
        valores = sorted(float(f[parte]) / float(f["distancia"]) for f in reparto)
        minimo[parte], maximo[parte] = valores[0], valores[-1]
    # El peso y la ley no dependen del traspaso: el texto da una sola cifra.
    assert all(pct(minimo[p]) == pct(maximo[p]) for p in ("peso", "ley"))
    esperadas = {
        "distancia_peso": pct(minimo["peso"]),
        "distancia_ley": pct(minimo["ley"]),
        "distancia_definitivo_min": pct(minimo["precio_definitivo"]),
        "distancia_definitivo_max": pct(maximo["precio_definitivo"]),
        "distancia_resto_min": pct(minimo["sin_causa"]),
        "distancia_resto_max": pct(maximo["sin_causa"]),
        "distancia_medicion_min": pct(1 - maximo["sin_causa"]),
        "distancia_medicion_max": pct(1 - minimo["sin_causa"]),
        "concentrados_sin_ajuste": pct(float(ahora["parte_sin_ajuste"])),
        "concentrados_definitivo_min": pct(float(ahora["alza_definitivo_min"])),
        "concentrados_definitivo_max": pct(float(ahora["alza_definitivo_max"])),
        "concentrados_fino_alza": pct(float(ahora["cobre_fino_t"]) / float(antes["cobre_fino_t"]) - 1),
        "concentrados_bruto_alza": pct(float(ahora["peso_bruto_t"]) / float(antes["peso_bruto_t"]) - 1),
    }  # fmt: skip
    # El texto separa los años hasta 2015 y de 2016 a 2020.
    fino = {f["anio"]: 1000 * float(f["cobre_fino_kt"]) for f in leer("cochilco")}
    banco = {int(f["anio"]): float(f["cantidad_t"]) / fino[f["anio"]] for f in leer("banco_central")}
    assert list(banco) == list(range(2013, 2021))
    for tramo, anios in (("antes", range(2013, 2016)), ("despues", range(2016, 2021))):
        partes = sorted(banco[a] for a in anios)
        esperadas[f"banco_fino_{tramo}_min"] = pct(partes[0])
        esperadas[f"banco_fino_{tramo}_max"] = pct(partes[-1])
    cifras = informe.variables(lector, PARAMETROS, "hoy")
    assert {c: cifras[c] for c in esperadas} == esperadas
    parrafo = TEXTO.split("Buena parte de esa distancia")[1].split("**Límites**")[0]
    assert [c for c in esperadas if f"{{{{< var {c} >}}}}" not in parrafo] == []


def test_el_cobre_contenido_en_los_concentrados_corresponde_a_cochilco(publicados, lector):
    """Recalcula la frase del informe y la del documento, sin usar el código del informe."""
    with (cli.CONTRASTE / "cochilco.csv").open(encoding="utf-8") as archivo:
        fino = {int(f["anio"]): float(f["cobre_fino_kt"]) for f in csv.DictReader(archivo)}
    variante = "precio internacional en cátodos y concentrados"
    cantidad = {f["tramo"]: f["cantidad"] for f in publicados["variantes"]
                if (f["subindice"], f["variante"]) == ("Concentrados de cobre", variante)}  # fmt: skip
    nivel, distancias = 1.0, {}
    for anio in range(2013, 2026):
        nivel *= cantidad[f"{anio - 1}–{anio}"]
        distancias[anio] = nivel / (fino[anio] / fino[2012]) - 1
    assert nivel == pytest.approx(cantidad["2012–2025"], abs=1e-4)
    assert max(distancias, key=distancias.get) == 2025
    alza, estimada, dista = (
        f"{100 * v:.0f}%" for v in (fino[2025] / fino[2012] - 1, nivel - 1, -min(distancias.values()))
    )

    cifras = informe.variables(lector, PARAMETROS, "hoy")
    nombres = ["concentrados_fino_alza_total", "concentrados_alza_equivalente",
               "concentrados_equivalente_dista"]  # fmt: skip
    assert [cifras[n] for n in nombres] == [alza, estimada, dista]
    parrafo = next(p for p in TEXTO.splitlines() if p.startswith("La cantidad de concentrados"))
    assert [n for n in nombres if f"{{{{< var {n} >}}}}" not in parrafo] == []
    documento = (cli.RAIZ / "docs" / "indices_2012_2026.md").read_text(encoding="utf-8")
    parrafo = next(p for p in documento.splitlines() if p.startswith("**Cobre, 2012–2025.**"))
    for frase in (f"contienen sube {alza}, según Cochilco", f"la cantidad sube {estimada}",
                  f"queda hasta {dista} por debajo"):  # fmt: skip
        assert frase in parrafo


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
    filas += [[n, numero(i)] for n, i in zip(nombres, [*x.ivu_por_calculo("No cobre"), sin_oro], strict=True)]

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


def test_el_cuadro_del_readme_corresponde_a_las_tablas(lector):
    x, pct, grupos = lector, informe.pct, ("Total cobre", "No cobre", "Total")
    filas = {
        "En dólares FOB": [pct(x.cambio(g)[0]) for g in grupos],
        "Deflactado por el índice de valor unitario": [pct(x.cambio(g)[1]) for g in grupos],
        "Deflactado, rango según el cálculo":
            [" a ".join(map(pct, x.rango_deflactado(g))) for g in grupos],
        "Deflactado, con todos los registros": [pct(x.cambio(g, TODOS)[1]) for g in grupos],
    }  # fmt: skip
    readme = (cli.RAIZ / "README.md").read_text(encoding="utf-8")
    menor, mayor = map(pct, x.rango_deflactado("No cobre", otros=True))
    assert f"y los otros cuatro, entre {menor} y {mayor}." in readme
    lineas = set(readme.splitlines())
    esperadas = [f"| {n} | " + " | ".join(f) + " |" for n, f in filas.items()]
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
