"""Distancia de los concentrados con el Banco Central: cálculo y cifras del documento."""

import csv
import math
from itertools import pairwise

import pytest
from conftest import fila

from expochile import cli, concentrados
from expochile.concentrados import ErrorConcentrados, Registro
from expochile.informe import mm, numero, pct

FIN = 2025
PRECIOS = {(a, m): 100.0 for a in range(2012, 2027) for m in range(1, 13)}

# Cobre fino que Chile exporta en concentrados, de 2012 a 2025, en miles de toneladas: hoja
# "Tabla 8.14" de la base de datos del Anuario 2025 de Cochilco. Solo comprueba la serie usada.
ANUARIO_2025 = [
    2093.5, 2534.3, 2762.9, 2724.8, 2834.7, 2995.1, 3296.5,
    3515.5, 3351.0, 3311.3, 2937.1, 3203.0, 3735.5, 3824.0,
]  # fmt: skip


def leer(ruta):
    """Filas con números. Los vacíos quedan como nulos y los textos, igual."""

    def valor(texto):
        try:
            return float(texto) if texto else None
        except ValueError:
            return texto

    with ruta.open(encoding="utf-8", newline="") as archivo:
        return [{c: valor(v) for c, v in f.items()} for f in csv.DictReader(archivo)]


@pytest.fixture(scope="module")
def anual():
    return {int(f["anio"]): f for f in leer(cli.CONTRASTE / "concentrados.csv")}


@pytest.fixture(scope="module")
def reparto():
    return leer(cli.CONTRASTE / "reparto.csv")


@pytest.fixture(scope="module")
def seccion():
    documento = (cli.RAIZ / "docs" / "indices_2012_2026.md").read_text(encoding="utf-8")
    return documento.split("#### 7.1.1 ")[1].split("\n### ")[0]


def registro(anio=2020, mes=1, fob=100.0, original=100.0, neto=1e6, bruto=1e6):
    return Registro(anio, mes, "1", "1/1", fob, original, neto, bruto)


# --- Cálculo


def test_el_precio_definitivo_solo_cambia_los_registros_sin_ajuste():
    # Embarque de enero: precio de diciembre anterior y de abril.
    precios = PRECIOS | {(2019, 12): 80.0, (2020, 4): 120.0}
    assert concentrados.cambio_precio(precios, 2020, 1) == 1.5
    assert concentrados.definitivo(registro(), precios, 1.0) == pytest.approx(150)
    assert concentrados.definitivo(registro(), precios, 0.5) == pytest.approx(100 * 1.5**0.5)
    assert concentrados.definitivo(registro(fob=110.0), precios, 1.0) == 110
    del precios[2020, 4]
    assert concentrados.definitivo(registro(), precios, 1.0) == 100


def test_el_traspaso_recupera_una_pendiente_conocida():
    precios = PRECIOS | {(2020, m): 100.0 + 5 * m for m in range(1, 13)}
    registros = [
        registro(mes=m, fob=100 * 1.02 * concentrados.cambio_precio(precios, 2020, m) ** 0.6)
        for m in range(1, 10)
    ]
    # Ni los anteriores a 2018, ni los pequeños, ni los que no traen ajuste intervienen.
    ajenos = [registro(anio=2017, fob=150.0), registro(fob=150.0, bruto=1e5), registro()]
    assert concentrados.estimar_traspaso([*registros, *ajenos], precios) == pytest.approx(0.6)
    with pytest.raises(ErrorConcentrados, match="traspaso"):
        concentrados.estimar_traspaso(ajenos, precios)


def test_las_partes_reproducen_un_caso_a_mano(conexion):
    """El peso pasa de seco a húmedo, el mineral pierde ley y el precio final sube."""
    filas = []
    for anio in range(2013, 2026):
        neto = 900.0 if anio == 2013 else 1000.0
        filas.append(fila(anio, 1, "26030000", "1", 2000.0, neto, peso_bruto=1000.0))
        # Un embarque ya ajustado, para estimar el traspaso. Su celda no tiene par.
    filas.append(fila(2019, 2, "26030000", "9", 1.1 * 2e6, 1e6, fob_original=2e6))
    filas.append(fila(2020, 3, "26030000", "9", 2e6 * 1.001, 1e6, fob_original=2e6))
    precios = PRECIOS | {(2019, 5): 110.0, (2025, 4): 120.0}
    brutos = {a: 1.0 for a in range(2013, 2026)} | {2019: 1001.0, 2020: 1001.0}
    fino = {a: 0.3 * brutos[a] for a in brutos} | {2025: 0.25}
    precio = {a: 100.0 for a in brutos} | {2025: 150.0}
    con = conexion(filas)
    con.execute(
        "CREATE TABLE oficial_codigo AS SELECT 2020 AS anio, 4000000.0 AS valor, "
        "'monto' AS medida, 'anual' AS frecuencia, '26030000' AS concepto"
    )
    salida, reparto = concentrados.calcular(
        con, 2025, precios, {"precio": precio, "valor": precio}, fino
    )
    ultimo = dict(zip(concentrados.COLUMNAS, salida[-1], strict=True))
    assert ultimo["ivu_proyecto"] == pytest.approx(90)
    assert ultimo["ivu_bruto"] == pytest.approx(100)
    assert ultimo["ivu_definitivo_max"] == pytest.approx(120)
    assert ultimo["ivu_fino_max"] == pytest.approx(144)
    completo = dict(zip(concentrados.COLUMNAS_REPARTO, reparto[-1], strict=True))
    esperado = {"peso": 1 / 0.9, "precio_definitivo": 1.2, "ley": 1.2, "sin_causa": 150 / 144}
    for parte, factor in esperado.items():
        assert completo[parte] == pytest.approx(math.log(factor), abs=2e-6)


def test_falta_un_anio_de_cochilco(tmp_path):
    ruta = tmp_path / "cochilco.csv"
    lineas = (cli.CONTRASTE / "cochilco.csv").read_text(encoding="utf-8").splitlines()
    ruta.write_text("\n".join(x for x in lineas if not x.startswith("2016,")), encoding="utf-8")
    with pytest.raises(ErrorConcentrados, match="cobre fino de 2016"):
        concentrados.leer_series(cli.INFORME / "datos", ruta, FIN)


def test_leer_tablas_devuelve_lo_que_guardar_escribe(tmp_path):
    cochilco = (2012, 2092.3, "Anuario", "Tabla 13.2", "https://x.cl/a.pdf", "ab" * 32)
    concentrados.guardar(tmp_path / "cochilco.csv", concentrados.COLUMNAS_COCHILCO, [cochilco])
    banco = (2013, 2482694, "Indicadores", "Principales productos", "https://x.cl/b.pdf", "cd" * 32)
    concentrados.guardar(
        tmp_path / "banco_central.csv", concentrados.COLUMNAS_BANCO_CENTRAL, [banco]
    )
    fila_anual = (2013, *[0.5] * (len(concentrados.COLUMNAS) - 2), None)
    concentrados.guardar(tmp_path / "concentrados.csv", concentrados.COLUMNAS, [fila_anual])
    with pytest.raises(ErrorConcentrados, match="reparto.csv: ejecuta make concentrados"):
        concentrados.leer_tablas(tmp_path)
    fila_reparto = (2025, *[0.25] * (len(concentrados.COLUMNAS_REPARTO) - 1))
    concentrados.guardar(tmp_path / "reparto.csv", concentrados.COLUMNAS_REPARTO, [fila_reparto])
    tablas = concentrados.leer_tablas(tmp_path)
    assert [tuple(f.values()) for f in tablas["contraste_cochilco"]] == [cochilco]
    assert [tuple(f.values()) for f in tablas["contraste_banco_central"]] == [banco]
    assert [tuple(f.values()) for f in tablas["contraste_concentrados"]] == [fila_anual]
    assert [tuple(f.values()) for f in tablas["contraste_reparto"]] == [fila_reparto]


# --- Tablas publicadas


def test_las_tablas_corresponden_a_las_del_informe(anual, reparto):
    """Si falla después de actualizar los datos, hay que ejecutar make concentrados."""
    datos = cli.INFORME / "datos"
    publicado = {
        int(f["anio"]): f["ivu_encadenado"]
        for f in leer(datos / "indices.csv")
        if (f["variante"], f["subindice"]) == ("principal", concentrados.PRODUCTO)
    }
    eslabones = {
        f["tramo"]: f["ivu"]
        for f in leer(datos / "variantes.csv")
        if (f["variante"], f["subindice"]) == ("peso bruto", concentrados.PRODUCTO)
    }
    assert list(anual) == list(range(concentrados.INICIO, FIN + 1))
    for anio, f in anual.items():
        propio = 100 * publicado[anio] / publicado[concentrados.INICIO]
        assert f["ivu_proyecto"] == pytest.approx(propio, abs=1e-4)
    for a, b in pairwise(anual):
        cambio = anual[b]["ivu_bruto"] / anual[a]["ivu_bruto"]
        assert cambio == pytest.approx(eslabones[f"{a}–{b}"], abs=2e-6)

    _, central, fino = concentrados.leer_series(datos, cli.CONTRASTE / "cochilco.csv", FIN)
    for anio, f in anual.items():
        assert f["cobre_fino_t"] == fino[anio]
        assert f["ley"] == pytest.approx(fino[anio] / f["peso_bruto_t"], abs=1e-6)
        for medida in ("precio", "valor"):
            indice = 100 * central[medida][anio] / central[medida][concentrados.INICIO]
            assert f[f"{'ivu' if medida == 'precio' else 'valor'}_banco_central"] == pytest.approx(
                indice, abs=1e-6
            )

    assert [int(f["hasta"]) for f in reparto] == [FIN - 1, FIN - 1, FIN, FIN]
    for f, extremo in zip(reparto, ["min", "max"] * 2, strict=True):
        partes = [f[p] for p in ("peso", "precio_definitivo", "ley", "sin_causa")]
        assert sum(partes) == pytest.approx(f["distancia"], abs=3e-6)
        ultimo = anual[int(f["hasta"])]
        queda = math.log(ultimo["ivu_banco_central"] / ultimo[f"ivu_fino_{extremo}"])
        assert f["sin_causa"] == pytest.approx(queda, abs=3e-6)


def test_diccionario_describe_las_tablas_de_contraste():
    diccionario = (cli.RAIZ / "docs" / "diccionario_datos.md").read_text(encoding="utf-8")
    for nombre in concentrados.TABLAS:
        texto = diccionario.split(f"### `{nombre}.csv`")[1].split("###")[0]
        columnas = leer(cli.CONTRASTE / f"{nombre}.csv")[0]
        assert [c for c in columnas if f"`{c}`" not in texto] == []


# --- Cifras de la sección 7.1.1 de docs/indices_2012_2026.md


def rango(valores, separador=" a "):
    """Extremos redondeados; una sola cifra si coinciden."""
    return separador.join(dict.fromkeys(pct(v) for v in sorted(valores)))


def extremos(valores):
    return rango([min(valores), max(valores)], " y ")


def test_el_cuadro_del_documento_corresponde_a_la_tabla(anual, reparto, seccion):
    final = anual[FIN]
    partes = [f for f in reparto if f["hasta"] == FIN]

    def alza(*columnas):
        return rango([final[c] / 100 - 1 for c in columnas])

    def parte(nombre):
        return rango([f[nombre] / f["distancia"] for f in partes])

    esperadas = [
        ["Este proyecto", alza("ivu_proyecto"), ""],
        ["Con peso bruto en todos los años", alza("ivu_bruto"), parte("peso")],
        ["Además, con precio definitivo estimado en 2025",
         alza("ivu_definitivo_min", "ivu_definitivo_max"), parte("precio_definitivo")],
        ["Además, por tonelada de cobre fino",
         alza("ivu_fino_min", "ivu_fino_max"), parte("ley")],
        ["Banco Central", alza("ivu_banco_central"),
         f"Sin causa establecida: {parte('sin_causa')}"],
    ]  # fmt: skip
    lineas = seccion.splitlines()
    texto = [f"| {' | '.join(f)} |".replace("|  |", "| |") for f in esperadas]
    assert [t for t in texto if t not in lineas] == []


def test_el_texto_del_documento_corresponde_a_la_tabla(anual, reparto, seccion):
    inicio, previo, salto, final = (anual[a] for a in (2013, 2015, 2016, FIN))
    revisado = anual[2020]
    corto = [f for f in reparto if f["hasta"] == FIN - 1]
    variantes = {
        f["variante"]: f["efecto_cantidad"]
        for f in leer(cli.INFORME / "datos" / "variantes.csv")
        if (f["subindice"], f["tramo"]) == ("Total cobre", f"2012–{FIN}")
    }

    def alza(columna, a, b):
        return pct(b[columna] / a[columna] - 1)

    def definitivo(f):
        return rango([f["alza_definitivo_min"], f["alza_definitivo_max"]], " y ")

    def parte(nombre, signo=1):
        return rango([signo * f[nombre] / f["distancia"] for f in corto], " y ")

    fino = [numero(f["cobre_fino_t"] / 1000, 0) for f in (inicio, final)]
    cobre_2012 = next(f for f in leer(cli.CONTRASTE / "cochilco.csv") if f["anio"] == 2012)
    peso_2012 = sum(
        f["peso_bruto_t"] for f in leer(cli.INFORME / "datos" / "cobre_mensual.csv")
        if (f["producto"], f["anio"]) == (concentrados.PRODUCTO, 2012)
    )  # fmt: skip
    ley_2012 = 1000 * cobre_2012["cobre_fino_kt"] / peso_2012
    assert ley_2012 < inicio["ley"]
    frases = [
        f"declaraba seco, con un neto de {pct(inicio['neto_bruto_seco'])} del bruto",
        f"baja de US$ {mm(variantes['principal'])} a {mm(variantes['peso bruto'])} MM",
        f"El {pct(final['parte_sin_ajuste'])} del valor de {FIN} conserva el precio declarado",
        f"el valor de ese año sube entre {definitivo(final)}",
        f"da entre {definitivo(revisado)} para 2020",
        f"la tabla revisada de Aduanas, {pct(revisado['alza_oficial'], 1)}",
        f"{pct(corto[0]['traspaso'])} del cambio de precio",
        f"pasó de {fino[0]} a {fino[1]} miles de toneladas entre 2013 y {FIN} "
        f"(+{alza('cobre_fino_t', inicio, final)})",
        f"El peso bruto subió {alza('peso_bruto_t', inicio, final)}",
        f"bajó de {pct(inicio['ley'], 1)} a {pct(final['ley'], 1)}",
        f"en 2012 la ley era de {pct(ley_2012, 1)}, menor que en 2013",
        f"el cobre fino exportado sube {alza('cobre_fino_t', previo, salto)}",
        f"Banco Central baja {pct(1 - salto['cantidad_banco_central'] / previo['cantidad_banco_central'])}",
        f"es {numero(final['ivu_bruto_puerto'])} con celdas por región y puerto, "
        f"{numero(final['ivu_bruto_sin_pais'])} sin separar por país y "
        f"{numero(final['ivu_bruto'])} con el cálculo habitual",
        f"la distancia es de {numero(100 * corto[0]['distancia'], 0)} puntos logarítmicos: "
        f"{parte('peso')} corresponde al peso, {parte('ley')} a la ley y "
        f"{parte('sin_causa')} queda sin causa. "
        f"El precio definitivo resta entre {parte('precio_definitivo', -1)}",
    ]
    assert [f for f in frases if f not in seccion] == []

    # Afirmaciones sin cifra.
    assert 0.4 < inicio["parte_seca"] < 0.55  # "cerca de la mitad"
    assert max(anual[a]["parte_sin_ajuste"] for a in range(2013, 2017)) < 0.02  # "casi todos"
    crecimiento = final["fob_usd"] / inicio["fob_usd"] * 100
    corregido = [crecimiento * (1 + final[f"alza_definitivo_{e}"]) for e in ("min", "max")]
    assert corregido[0] < final["valor_banco_central"] < corregido[1]  # "en línea"


def test_la_cantidad_del_banco_central_corresponde_a_su_tabla(anual, seccion):
    banco = {int(f["anio"]): f["cantidad_t"] for f in leer(cli.CONTRASTE / "banco_central.csv")}
    fino = {a: anual[a]["cobre_fino_t"] for a in banco}
    sobre_fino = {a: banco[a] / fino[a] for a in banco}
    cuadro = {
        "Miles de toneladas": [str(a) for a in banco],
        "Banco Central": [numero(v / 1000, 0) for v in banco.values()],
        "Cochilco, cobre fino": [numero(v / 1000, 0) for v in fino.values()],
        "Banco Central sobre Cochilco": [pct(v) for v in sobre_fino.values()],
    }
    lineas = seccion.splitlines()
    assert [n for n, v in cuadro.items() if f"| {n} | {' | '.join(v)} |" not in lineas] == []

    antes = range(concentrados.INICIO, concentrados.SEPARACION)
    sobre_bruto = [banco[a] / anual[a]["peso_bruto_t"] for a in antes]
    implicita = {a: f["cantidad_banco_central"] for a, f in anual.items()}
    bajas = [1 - serie[2016] / serie[2015] for serie in (banco, implicita)]
    frases = [
        f"Hasta 2015 queda entre {extremos([sobre_fino[a] for a in antes])} del cobre fino de "
        f"Cochilco y entre {extremos(sobre_bruto)} del peso bruto",
        f"En 2016 baja {pct(bajas[0])}, igual que la cantidad implícita en el índice",
    ]
    assert [f for f in frases if f not in seccion] == []
    assert bajas[0] == pytest.approx(bajas[1], abs=5e-4)  # "igual"


def test_el_anuario_2025_confirma_la_serie_de_cochilco(seccion):
    usada = {int(f["anio"]): f["cobre_fino_kt"] for f in leer(cli.CONTRASTE / "cochilco.csv")}
    otra = dict(zip(range(2012, FIN + 1), ANUARIO_2025, strict=True))
    assert otra[FIN] == usada[FIN]
    alzas = [pct(serie[FIN] / serie[concentrados.INICIO] - 1) for serie in (usada, otra)]
    assert alzas[0] == alzas[1]
    distancia = max(abs(otra[a] / usada[a] - 1) for a in usada)
    frases = [
        f"trae {numero(usada[FIN])} miles de toneladas para {FIN}",
        f"el alza entre 2013 y {FIN} también es de {alzas[0]}",
        f"ningún año desde 2012 se aparta más de {pct(distancia, 1)} de la serie usada",
    ]
    assert [f for f in frases if f not in seccion] == []


@pytest.mark.parametrize(
    ("tabla", "anios"),
    [("cochilco", range(2012, FIN + 1)), ("banco_central", range(concentrados.INICIO, 2021))],
)
def test_el_documento_cita_las_fuentes_de_la_tabla(seccion, tabla, anios):
    filas = leer(cli.CONTRASTE / f"{tabla}.csv")
    assert {f["enlace"] for f in filas if f["enlace"] not in seccion} == set()
    assert all(len(f["sha256"]) == 64 for f in filas)
    assert [f["anio"] for f in filas] == list(anios)
