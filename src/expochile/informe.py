"""Prepara el informe: tablas publicables, cifras del texto, cuadros y gráficos.

Quarto solo compone la página. Todos los números propios salen de aquí.
"""

import hashlib
import re
from pathlib import Path
from typing import Any

import duckdb

from expochile import descarga, graficos, tablero

SUMAS = "SHA256SUMS"
PRODUCTOS = 9
Datos = graficos.Datos
MESES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
    "octubre", "noviembre", "diciembre",
]  # fmt: skip

# Tablas agregadas que acompañan al informe. Se redondean para que los decimales
# finales no dependan del equipo.
CONSULTAS = {
    "exportaciones": """
        SELECT anio, meses,
            CASE WHEN grupo IN ('Total', 'No cobre') THEN grupo ELSE 'Cobre' END AS grupo,
            round(sum(fob_usd), 2) AS fob_usd,
            round(sum(fob_mismos_meses_anio_anterior_usd), 2) AS fob_mismos_meses_anio_anterior_usd
        FROM resumen_anual GROUP BY ALL ORDER BY ALL
    """,
    "descomposicion": """
        SELECT subindice, anio, round(COLUMNS([
            'fob_anterior', 'fob_actual', 'variacion', 'valor_unitario', 'cantidad',
            'nuevos_discontinuados', 'sin_celda_comparable', 'no_descomponible']), 2),
            round(cobertura_anterior, 6) AS cobertura_anterior,
            round(cobertura_actual, 6) AS cobertura_actual
        FROM descomposicion ORDER BY ALL
    """,
    "indices": """
        SELECT variante, subindice, anio, parcial, marcado, round(COLUMNS([
            'laspeyres', 'paasche', 'fisher', 'indice_cantidad', 'ivu_encadenado',
            'cantidad_encadenada']), 6)
        FROM anual WHERE variante IN ('principal', 'sin atípicos') ORDER BY ALL
    """,
    "variantes": """
        SELECT subindice, tramo, variante,
            round(efecto_valor_unitario, 2) AS efecto_valor_unitario,
            round(efecto_cantidad, 2) AS efecto_cantidad, misma_lectura
        FROM robustez ORDER BY ALL
    """,
    "directa": """
        SELECT subindice, publicar_ambos, round(COLUMNS([
            'ivu_encadenado', 'ivu_directo', 'distancia', 'cobertura_anterior',
            'cobertura_actual']), 6)
        FROM directa ORDER BY ALL
    """,
    "categorias": """
        SELECT anio, CASE WHEN grupo = 'No cobre' THEN grupo ELSE 'Cobre' END AS grupo, categoria,
            round(sum(efecto_valor_unitario), 2) AS valor_unitario,
            round(sum(efecto_cantidad), 2) AS cantidad
        FROM productos GROUP BY ALL ORDER BY ALL
    """,
    "contrastes": """
        SELECT fuente, subindice, variante, count(*) AS periodos,
            round(corr(propio, externo), 6) AS correlacion,
            round(100 * avg(abs(propio - externo)), 6) AS distancia_media_absoluta
        FROM contrastes GROUP BY ALL ORDER BY ALL
    """,
    "provisorios": """
        SELECT anio, semestre, grupo, round(fob_usd, 2) AS fob_usd,
            round(fob_provisorio_usd, 2) AS fob_provisorio_usd
        FROM provisorios ORDER BY ALL
    """,
    "tablero_fob": """
        SELECT anio, meses, sector, producto, round(COLUMNS([
            'fob_usd', 'fob_mismos_meses_anio_anterior_usd']), 2)
        FROM tablero_fob ORDER BY ALL
    """,
    "tablero_sumas": """
        SELECT anio, producto, atipico, round(COLUMNS([
            'fob_anterior', 'fob_actual', 'suma_laspeyres', 'suma_paasche']), 2)
        FROM tablero_sumas ORDER BY ALL
    """,
    "comparables": """
        SELECT comparable, fuente, medida, anio, round(valor, 6) AS valor
        FROM comparables ORDER BY ALL
    """,
}
ORIGEN = {
    "serie": ["resumen_anual", "provisorios", "tablero_fob"],
    "indices": ["anual", "descomposicion", "robustez", "directa", "productos", "contrastes",
                "tablero_sumas", "comparables"],  # fmt: skip
}


class ErrorInforme(RuntimeError):
    """Falta una tabla o el texto del informe ya no corresponde a los datos."""


def mm(valor: float) -> str:
    """Dólares a millones, con separador de miles."""
    return graficos.miles(valor / 1e6)


def numero(valor: float, decimales: int = 1) -> str:
    # Sumar cero evita que un valor mínimo negativo se escriba "−0".
    texto = f"{round(valor, decimales) + 0.0:,.{decimales}f}"
    return texto.translate(str.maketrans({",": ".", ".": ",", "-": "−"}))


def pct(valor: float, decimales: int = 0) -> str:
    return f"{numero(100 * valor, decimales)}%"


def cuadro(encabezado: list[str], filas: list[list[str]]) -> str:
    """Tabla Markdown: la primera columna a la izquierda y las demás a la derecha."""
    lineas = [encabezado, [":--", *["--:"] * (len(encabezado) - 1)], *filas]
    return "\n".join("| " + " | ".join(linea) + " |" for linea in lineas) + "\n"


def publicar_datos(indicadores: Path, destino: Path) -> tuple[Datos, list[str]]:
    """Escribe las tablas agregadas y devuelve sus filas y cuáles cambiaron."""
    previas = {}
    if (destino / SUMAS).exists():
        for linea in (destino / SUMAS).read_text(encoding="utf-8").splitlines():
            suma, nombre = linea.split("  ")
            previas[nombre] = suma
    destino.mkdir(parents=True, exist_ok=True)
    datos: Datos = {}
    sumas = {}
    with duckdb.connect(config={"threads": 1}) as con:
        for carpeta, tablas in ORIGEN.items():
            for tabla in tablas:
                ruta = indicadores / carpeta / f"{tabla}.parquet"
                if not ruta.exists():
                    raise ErrorInforme(f"Falta {ruta.name}: ejecuta make serie y make indices")
                con.read_parquet(str(ruta)).create_view(f"origen_{tabla}")
        for nombre, consulta in CONSULTAS.items():
            for tabla in sum(ORIGEN.values(), []):
                consulta = consulta.replace(f"FROM {tabla}", f"FROM origen_{tabla}")
            resultado = con.execute(consulta)
            columnas = [c[0] for c in resultado.description or []]
            datos[nombre] = [dict(zip(columnas, f, strict=True)) for f in resultado.fetchall()]
            ruta = destino / f"{nombre}.csv"
            con.sql(consulta).write_csv(str(ruta))
            sumas[ruta.name] = hashlib.sha256(ruta.read_bytes()).hexdigest()
    texto = "".join(f"{suma}  {nombre}\n" for nombre, suma in sorted(sumas.items()))
    (destino / SUMAS).write_text(texto, encoding="utf-8")
    cambios = sorted(n for n in sumas | previas if previas.get(n) != sumas.get(n))
    return datos, cambios


class Lector:
    """Consultas sobre las tablas publicadas, para el texto y los cuadros."""

    def __init__(self, datos: Datos, parametros: dict[str, Any]) -> None:
        self.datos = datos
        self.inicio = parametros["ivu"]["anio_base"]
        self.respuesta = parametros["lectura"]["anio_respuesta"]
        self.final = parametros["periodo"]["anio_final"]
        self.tramo = f"{self.inicio}–{self.respuesta}"
        self.tramo_final = f"{self.final - 1}–{self.final}"

    def partes(self, subindice: str, desde: int, hasta: int) -> dict[str, float]:
        filas = [f for f in self.datos["descomposicion"]
                 if f["subindice"] == subindice and desde <= f["anio"] <= hasta]  # fmt: skip
        campos = ["variacion", "valor_unitario", "cantidad", "nuevos_discontinuados",
                  "sin_celda_comparable", "no_descomponible"]  # fmt: skip
        return {c: sum(f[c] for f in filas) for c in campos}

    def indice(self, subindice: str, anio: int, variante: str = "principal") -> dict[str, Any]:
        return next(f for f in self.datos["indices"] if f["subindice"] == subindice
                    and f["anio"] == anio and f["variante"] == variante)  # fmt: skip

    def variantes(self, subindice: str, tramo: str) -> list[dict[str, Any]]:
        """Las que cuentan para decidir si una conclusión es robusta."""
        return [f for f in self.datos["variantes"] if f["subindice"] == subindice
                and f["tramo"] == tramo and f["variante"] not in ("FOB original", "cátodos por país")
                and f["misma_lectura"] is not None]  # fmt: skip

    def rango(self, subindice: str, campo: str, tramo: str) -> tuple[float, float]:
        valores = [f[campo] for f in self.variantes(subindice, tramo)]
        return min(valores), max(valores)

    def exportado(self, grupo: str, anio: int) -> dict[str, Any]:
        return next(f for f in self.datos["exportaciones"]
                    if f["grupo"] == grupo and f["anio"] == anio)  # fmt: skip

    def provisorio(self, anio: int, semestre: int) -> float:
        f = next(f for f in self.datos["provisorios"]
                 if (f["anio"], f["semestre"], f["grupo"]) == (anio, semestre, "Cobre"))  # fmt: skip
        return f["fob_provisorio_usd"] / f["fob_usd"]

    def concentrados(self, desde: int, hasta: int) -> tuple[float, float]:
        """Precio de los concentrados entre dos años: este índice y el del Banco Central."""
        nombre = "Concentrados de cobre"
        propio = [self.indice(nombre, a)["ivu_encadenado"] for a in (desde, hasta)]
        central = {
            f["anio"]: f["valor"] for f in self.datos["comparables"]
            if (f["comparable"], f["fuente"], f["medida"]) == (nombre, "Banco Central", "precio")
        }  # fmt: skip
        return propio[1] / propio[0], central[hasta] / central[desde]

    def categorias(self) -> list[dict[str, Any]]:
        """Categorías no cobre con mayor efecto, sumadas en el tramo de la respuesta."""
        sumas: dict[str, dict[str, Any]] = {}
        for f in self.datos["categorias"]:
            if f["grupo"] == "No cobre" and f["anio"] <= self.respuesta:
                s = sumas.setdefault(
                    f["categoria"],
                    {"categoria": f["categoria"], "valor_unitario": 0.0, "cantidad": 0.0},
                )
                s["valor_unitario"] += f["valor_unitario"]
                s["cantidad"] += f["cantidad"]
        orden = sorted(sumas.values(), key=lambda s: -abs(s["valor_unitario"]) - abs(s["cantidad"]))
        return [s for s in orden if not s["categoria"].startswith("Resto")][:PRODUCTOS]


def revisar_lectura(x: Lector) -> None:
    """El texto del informe afirma esto. Si deja de cumplirse, hay que reescribirlo."""
    cobre, no_cobre, total = (
        x.partes(s, x.inicio + 1, x.respuesta) for s in ("Total cobre", "No cobre", "Total")
    )
    c26, n26 = (x.partes(s, x.final, x.final) for s in ("Total cobre", "No cobre"))

    def robusta(subindice: str, tramo: str = x.tramo) -> bool:
        return all(f["misma_lectura"] for f in x.variantes(subindice, tramo))

    signos = all(f["efecto_valor_unitario"] > 0 and f["efecto_cantidad"] > 0
                 for f in x.variantes("Total", x.tramo))  # fmt: skip
    respuesta = x.respuesta
    concentrados = x.concentrados(2013, 2016)
    afirmaciones = {
        "en cobre domina el valor unitario, en todas las variantes":
            cobre["valor_unitario"] > cobre["cantidad"] > 0 and robusta("Total cobre"),
        "en no cobre domina la cantidad, en todas las variantes":
            no_cobre["cantidad"] > no_cobre["valor_unitario"] > 0 and robusta("No cobre"),
        "en el total ambos efectos son positivos y su orden no es robusto":
            signos and not robusta("Total") and total["cantidad"] > total["valor_unitario"],
        "en el tramo parcial el cobre sube por valor unitario y baja en cantidad":
            c26["valor_unitario"] > 0 > c26["cantidad"] and robusta("Total cobre", x.tramo_final),
        "en el tramo parcial ambos efectos de no cobre son positivos y domina el valor unitario":
            n26["valor_unitario"] > n26["cantidad"] > 0 and robusta("No cobre", x.tramo_final),
        "la cantidad de refinado baja y la de concentrados sube":
            x.indice("Cobre refinado", respuesta)["cantidad_encadenada"] < 100
            < x.indice("Concentrados de cobre", respuesta)["cantidad_encadenada"],
        "Laspeyres y Paasche se alejan en todos los años de no cobre y en ninguno de cobre":
            all(f["marcado"] == (f["subindice"] == "No cobre") for f in x.datos["indices"]
                if f["variante"] == "principal" and f["subindice"] in ("No cobre", "Total cobre")),
        "en concentrados el valor unitario baja más que el índice del Banco Central en 2013-2016":
            concentrados[0] < concentrados[1] < 1,
        "las tres categorías con mayor efecto cantidad son cerezas, litio y salmones":
            [c["categoria"] for c in sorted(x.categorias(), key=lambda c: -c["cantidad"])[:3]]
            == ["Cerezas", "Litio", "Salmones y truchas"],
    }  # fmt: skip
    if falsas := [texto for texto, cierta in afirmaciones.items() if not cierta]:
        raise ErrorInforme("Los datos ya no sostienen el texto del informe: " + "; ".join(falsas))


def variables(x: Lector, parametros: dict[str, Any], corte: str) -> dict[str, str]:
    """Cada cifra propia que aparece en el texto."""
    v: dict[str, str] = {"corte": corte}
    v["ultimo_mes"] = MESES[parametros["periodo"]["ultimo_mes_anio_final"] - 1]
    for clave, subindice in (("cobre", "Total cobre"), ("nocobre", "No cobre"), ("total", "Total")):
        for sufijo, desde, hasta in (
            ("", x.inicio + 1, x.respuesta), ("_parcial", x.final, x.final),
        ):  # fmt: skip
            p = x.partes(subindice, desde, hasta)
            v[f"{clave}_var{sufijo}"] = mm(p["variacion"])
            v[f"{clave}_vu{sufijo}"] = mm(p["valor_unitario"])
            v[f"{clave}_q{sufijo}"] = mm(p["cantidad"])
            v[f"{clave}_vu_pct{sufijo}"] = pct(p["valor_unitario"] / p["variacion"])
            v[f"{clave}_q_pct{sufijo}"] = pct(p["cantidad"] / p["variacion"])
        p = x.partes(subindice, x.inicio + 1, x.respuesta)
        sin_explicar, p_total = p["sin_celda_comparable"] + p["no_descomponible"], p["variacion"]
        v[f"{clave}_sin_explicar_pct"] = pct(sin_explicar / p_total)
        for campo, corto in (("efecto_valor_unitario", "vu"), ("efecto_cantidad", "q")):
            minimo, maximo = x.rango(subindice, campo, x.tramo)
            v[f"{clave}_{corto}_min"], v[f"{clave}_{corto}_max"] = mm(minimo), mm(maximo)
    grupos = (("cobre", "Cobre"), ("nocobre", "No cobre"), ("total", "Total"))
    for clave, grupo in grupos:
        for anio in (x.inicio, x.respuesta, x.final):
            v[f"{clave}_fob_{anio}"] = mm(x.exportado(grupo, anio)["fob_usd"])
        f = x.exportado(grupo, x.final)
        cambio = f["fob_usd"] / f["fob_mismos_meses_anio_anterior_usd"] - 1
        v[f"{clave}_alza_parcial"] = pct(cambio)
    parcial = x.indice("Total cobre", x.final)
    v["cobre_ivu_parcial"] = pct(parcial["fisher"] - 1)
    v["cobre_cantidad_parcial"] = pct(1 - parcial["indice_cantidad"])
    refinado = x.indice("Cobre refinado", x.respuesta)["cantidad_encadenada"]
    concentrados = x.indice("Concentrados de cobre", x.respuesta)["cantidad_encadenada"]
    v["refinado_baja"] = pct(1 - refinado / 100)
    v["concentrados_alza"] = pct(concentrados / 100 - 1)
    for clave, variante in (("con", "principal"), ("sin", "sin atípicos")):
        i = x.indice("No cobre", x.respuesta, variante)
        v[f"nocobre_ivu_{clave}"] = numero(i["ivu_encadenado"])
        v[f"nocobre_cantidad_{clave}"] = numero(i["cantidad_encadenada"])
    v["cobre_ivu"] = numero(x.indice("Total cobre", x.respuesta)["ivu_encadenado"])
    directa = {f["subindice"]: f for f in x.datos["directa"]}
    v["cobre_ivu_directo"] = numero(100 * directa["Total cobre"]["ivu_directo"])
    v["nocobre_ivu_directo"] = numero(100 * directa["No cobre"]["ivu_directo"])
    marcados = [f for f in x.datos["indices"] if f["variante"] == "sin atípicos"
                and f["subindice"] == "No cobre" and f["marcado"]]  # fmt: skip
    v["eslabones"] = str(x.final - x.inicio)
    *primeros, ultimo = [str(f["anio"]) for f in marcados]
    v["marcados_anios"] = f"{', '.join(primeros)} y {ultimo}"
    cambian = {
        f["tramo"] for f in x.datos["variantes"]
        if f["subindice"] == "No cobre" and f["misma_lectura"] is False
        and f["variante"] not in ("FOB original", "cátodos por país")
    }  # fmt: skip
    v["nocobre_anios_inestables"] = str(len(cambian - {x.tramo}))
    v["total_variantes_opuestas"] = str(
        sum(not f["misma_lectura"] for f in x.variantes("Total", x.tramo))
    )
    v["provisorio_respuesta"] = pct(x.provisorio(x.respuesta, 2))
    v["provisorio_final"] = pct(x.provisorio(x.final, 2))
    for c in x.categorias():
        if c["categoria"] == "Litio":
            v["litio_vu"], v["litio_q"] = mm(c["valor_unitario"]), mm(c["cantidad"])
    for fila in x.datos["contrastes"]:
        if fila["fuente"] == "Banco Mundial" and fila["variante"] == "principal":
            v["bm_correlacion"] = numero(fila["correlacion"], 2)
    propio, central = x.concentrados(2013, 2016)
    v["concentrados_baja"], v["concentrados_baja_bc"] = pct(1 - propio), pct(1 - central)
    coberturas = [
        min(f["cobertura_anterior"], f["cobertura_actual"])
        for f in x.datos["descomposicion"] if f["subindice"] == "No cobre"
    ]  # fmt: skip
    v["cobertura_min"] = pct(min(coberturas))
    return v


def cuadros(x: Lector) -> dict[str, str]:
    grupos = {"Cobre": "Total cobre", "No cobre": "No cobre", "Total": "Total"}
    nombres = {
        "variacion": "**Variación**",
        "valor_unitario": "Valor unitario",
        "cantidad": "Cantidad",
        "nuevos_discontinuados": "Códigos nuevos o discontinuados",
        "sin_celda_comparable": "Sin celda comparable",
        "no_descomponible": "No descomponible",
    }

    def partes(desde: int, hasta: int) -> str:
        columnas = [x.partes(s, desde, hasta) for s in grupos.values()]
        filas = []
        for campo, nombre in nombres.items():
            celdas = [mm(c[campo]) for c in columnas]
            if campo == "variacion":
                celdas = [f"**{c}**" for c in celdas]
            else:
                celdas = [f"{t} ({pct(c[campo] / c['variacion'])})"
                          for t, c in zip(celdas, columnas, strict=True)]  # fmt: skip
            filas.append([nombre, *celdas])
        return cuadro(["US$ MM", *grupos], filas)

    variantes = []
    for f in x.variantes("Total", x.tramo):
        fila = [f["variante"][0].upper() + f["variante"][1:]]
        for s in grupos.values():
            g = next(v for v in x.datos["variantes"]
                     if (v["subindice"], v["tramo"], v["variante"]) == (s, x.tramo, f["variante"]))
            fila += [mm(g["efecto_valor_unitario"]), mm(g["efecto_cantidad"])]  # fmt: skip
        variantes.append(fila)
    variantes.sort(key=lambda f: f[0] != "Principal")
    series = [("Cobre refinado", "principal"), ("Concentrados de cobre", "principal"),
              ("Total cobre", "principal"), ("No cobre", "principal"),
              ("No cobre", "sin atípicos"), ("Total", "sin atípicos")]  # fmt: skip
    titulos = ["Refinado", "Concentrados", "Cobre", "No cobre", "No cobre sin atípicos",
               "Total sin atípicos"]  # fmt: skip

    def serie(campo: str) -> str:
        return cuadro(["Año", *titulos], [
            [str(a), *(numero(x.indice(s, a, v)[campo]) for s, v in series)]
            for a in range(x.inicio + 1, x.final + 1)
        ])  # fmt: skip

    pedidos = [("Banco Mundial", "Cobre refinado", "principal", "Cobre refinado"),
               ("Banco Central", "Cobre refinado", "principal", "Cobre refinado"),
               ("Banco Central", "Concentrados de cobre", "principal", "Concentrados"),
               ("Banco Central", "Total cobre", "principal", "Cobre"),
               ("Banco Central", "Total", "principal", "Total"),
               ("Banco Central", "Total", "sin atípicos", "Total sin atípicos")]  # fmt: skip
    contrastes = {(f["fuente"], f["subindice"], f["variante"]): f for f in x.datos["contrastes"]}
    filas = []
    for fuente, subindice, variante, nombre in pedidos:
        f = contrastes[fuente, subindice, variante]
        filas.append([f"{nombre} ({fuente})", numero(f["correlacion"], 2),
                      numero(f["distancia_media_absoluta"])])  # fmt: skip
    return {
        "respuesta": partes(x.inicio + 1, x.respuesta),
        "parcial": partes(x.final, x.final),
        "variantes": cuadro(
            ["Variante", "Cobre: valor unitario", "Cobre: cantidad", "No cobre: valor unitario",
             "No cobre: cantidad", "Total: valor unitario", "Total: cantidad"], variantes),
        "indices_valor_unitario": serie("ivu_encadenado"),
        "indices_cantidad": serie("cantidad_encadenada"),
        "contraste": cuadro(
            ["Índice y fuente", "Correlación", "Distancia media (puntos)"], filas),
    }  # fmt: skip


def revisar_texto(texto: str, cifras: dict[str, str], incluidos: set[str]) -> None:
    """Todo lo que el informe pide debe existir."""
    pedidas = set(re.findall(r"\{\{<\s*var\s+([\w.]+)\s*>\}\}", texto))
    archivos = set(re.findall(r"\{\{<\s*include\s+_cuadros/(\w+)\.md\s*>\}\}", texto))
    imagenes = set(re.findall(r"\(graficos/(\w+)\.svg\)", texto))
    esperadas = {n + s for n in graficos.GRAFICOS for s in ("", "_angosto")}
    if faltan := sorted((pedidas - set(cifras)) | (archivos - incluidos) | (imagenes - esperadas)):
        raise ErrorInforme(f"El informe usa elementos que no existen: {', '.join(faltan)}")


def preparar(
    parametros: dict[str, Any],
    indicadores: Path,
    manifiesto: Path,
    carpeta: Path,
    comparables: list[dict[str, Any]],
) -> list[str]:
    """Deja en informe/ todo lo que Quarto necesita. Devuelve las tablas que cambiaron."""
    datos, cambios = publicar_datos(indicadores, carpeta / "datos")
    x = Lector(datos, parametros)
    revisar_lectura(x)
    registros = descarga.vigentes(descarga.leer_manifiesto(manifiesto))
    fecha = max(f["fecha_descarga_utc"] for c, f in registros.items() if c.startswith("salidas_"))
    anio, mes, dia = fecha[:10].split("-")
    cifras = variables(x, parametros, f"{int(dia)} de {MESES[int(mes) - 1]} de {anio}")
    tablas = cuadros(x)
    revisar_texto((carpeta / "informe.qmd").read_text(encoding="utf-8"), cifras, set(tablas))
    lineas = "".join(f'{clave}: "{valor}"\n' for clave, valor in sorted(cifras.items()))
    (carpeta / "_variables.yml").write_text(lineas, encoding="utf-8")
    (carpeta / "_cuadros").mkdir(exist_ok=True)
    for nombre, tabla in tablas.items():
        (carpeta / "_cuadros" / f"{nombre}.md").write_text(tabla, encoding="utf-8")
    contenido = tablero.armar(datos, parametros, comparables, cifras["ultimo_mes"])
    (carpeta / "_tablero.html").write_text(tablero.pagina(contenido), encoding="utf-8")
    graficos.dibujar(datos | {"categorias_acumuladas": x.categorias()}, carpeta / "graficos")
    return cambios
