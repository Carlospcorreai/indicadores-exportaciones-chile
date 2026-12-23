"""Descarga y lee las series externas de contraste (config/externas.toml)."""

import csv
import io
import re
import statistics
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import openpyxl

from expochile import descarga
from expochile.enlaces import Recurso, leer_enlaces, nombre_archivo

TRIMESTRES = {"I": 1, "II": 2, "III": 3, "IV": 4}


class ErrorExternas(RuntimeError):
    """Una serie externa falta o no tiene la forma esperada."""


class _LectorCuadro(HTMLParser):
    """Encabezados y filas del cuadro: [(id de la serie, celdas)]."""

    def __init__(self) -> None:
        super().__init__()
        self.encabezado: list[str] = []
        self.filas: list[tuple[str, list[str]]] = []
        self._serie = ""
        self._celdas: list[str] = []
        self._texto: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._serie, self._celdas = "", []
        elif tag == "input" and (serie := dict(attrs).get("data-serie")):
            self._serie = serie
        elif tag in ("td", "th"):
            self._texto = []

    def handle_data(self, data: str) -> None:
        if self._texto is not None:
            self._texto.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._texto is not None:
            self._celdas.append("".join(self._texto).strip())
            self._texto = None
        elif tag == "tr":
            if self._serie:
                self.filas.append((self._serie, self._celdas))
            elif any(re.fullmatch(r"(I\.)?\d{4}", c) for c in self._celdas):
                self.encabezado = self._celdas


def _leer_series(html: str, series: dict[str, str]) -> list[tuple[str, str, float]]:
    """Serie, período tal como aparece en el encabezado y valor."""
    lector = _LectorCuadro()
    lector.feed(html)
    encontradas = dict(lector.filas)
    if faltan := sorted(set(series) - set(encontradas)):
        raise ErrorExternas(f"Banco Central: faltan las series {', '.join(faltan)}")
    registros = []
    for serie, nombre in series.items():
        celdas = encontradas[serie]
        if len(celdas) != len(lector.encabezado):
            raise ErrorExternas(f"Banco Central: {nombre} no calza con el encabezado")
        for periodo, texto in zip(lector.encabezado, celdas, strict=True):
            if re.fullmatch(r"((I|II|III|IV)\.)?\d{4}", periodo):
                valor = float(texto.replace(".", "").replace(",", "."))
                registros.append((nombre, periodo, valor))
    return registros


def leer_cuadro(html: str, series: dict[str, str]) -> list[tuple[str, int, int, float]]:
    """Serie, año, trimestre y valor de un cuadro trimestral del Banco Central."""
    registros = []
    for nombre, periodo, valor in _leer_series(html, series):
        trimestre, _, anio = periodo.partition(".")
        if trimestre not in TRIMESTRES:
            raise ErrorExternas("Banco Central: el cuadro no es trimestral")
        registros.append((nombre, int(anio), TRIMESTRES[trimestre], valor))
    return registros


def leer_cuadro_anual(html: str, series: dict[str, str]) -> list[tuple[str, int, float]]:
    """Serie, año y valor de un cuadro anual del Banco Central."""
    registros = []
    for nombre, periodo, valor in _leer_series(html, series):
        if not periodo.isdecimal():
            raise ErrorExternas("Banco Central: el cuadro no es anual")
        registros.append((nombre, int(periodo), valor))
    return registros


def _leer_hoja(ruta: Path, hoja: str) -> list[tuple[Any, ...]]:
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    filas = list(libro[hoja].iter_rows(values_only=True))
    libro.close()
    return filas


def _precio_de(
    filas: list[tuple[Any, ...]], titulo: str, unidad: str
) -> list[tuple[int, int, float]]:
    for numero, fila in enumerate(filas[:-1]):
        if titulo in fila:
            columna = fila.index(titulo)
            if filas[numero + 1][columna] != unidad:
                raise ErrorExternas(f"Banco Mundial: cambió la unidad de {titulo}")
            break
    else:
        raise ErrorExternas(f"Banco Mundial: no está la columna {titulo}")
    registros = []
    for fila in filas[numero + 2 :]:
        partes = re.fullmatch(r"(\d{4})M(\d{2})", str(fila[0]))
        if partes and isinstance(fila[columna], int | float):
            registros.append((int(partes[1]), int(partes[2]), float(fila[columna])))
    return registros


def leer_precio(ruta: Path, config: dict[str, Any]) -> list[tuple[int, int, float]]:
    """Año, mes y precio mensual, desde la planilla del Banco Mundial."""
    return _precio_de(_leer_hoja(ruta, config["hoja"]), config["columna"], config["unidad"])


def _recurso_mundial(html: str, config: dict[str, Any]) -> Recurso:
    urls = [
        url
        for url in leer_enlaces(html, config["pagina"])
        if re.search(config["patron"], nombre_archivo(url))
    ]
    if len(urls) != 1 or urlsplit(urls[0])[:2] != ("https", config["host"]):
        raise ErrorExternas(f"Banco Mundial: enlace no reconocido: {urls}")
    return Recurso("banco_mundial", "externas", None, urls[0])


def actualizar(config: dict[str, Any], crudos: Path, manifiesto: Path) -> dict[str, int]:
    """Descarga ambas series y registra cada versión con su SHA-256."""
    mundial = config["banco_mundial"]
    recurso = _recurso_mundial(descarga.leer_pagina(mundial["pagina"]), mundial)
    cuenta = descarga.actualizar([recurso], crudos, manifiesto)

    # La página del Banco Central cambia en cada visita: se guarda solo el cuadro.
    central = config["banco_central"]
    registros = leer_cuadro(descarga.leer_pagina(central["pagina"]), central["series"])
    texto = io.StringIO()
    escritor = csv.writer(texto, lineterminator="\n")
    escritor.writerow(["serie", "anio", "trimestre", "valor"])
    escritor.writerows(registros)
    contenido = texto.getvalue().encode()
    estado = _registrar(
        contenido, "banco_central", "precios.csv", central["pagina"], crudos, manifiesto
    )
    cuenta[estado] += 1

    for medida, pagina in config["comparables"]["paginas"].items():
        series = _series_anuales(config, medida)
        texto = io.StringIO()
        escritor = csv.writer(texto, lineterminator="\n")
        escritor.writerow(["serie", "anio", "valor"])
        escritor.writerows(leer_cuadro_anual(descarga.leer_pagina(pagina), series))
        clave, nombre = f"banco_central_{medida}", f"{medida}_anual.csv"
        contenido = texto.getvalue().encode()
        cuenta[_registrar(contenido, clave, nombre, pagina, crudos, manifiesto)] += 1
    return cuenta


def _series_anuales(config: dict[str, Any], medida: str) -> dict[str, str]:
    """Código completo de cada serie anual y su sigla (A1, C41...)."""
    patron = config["comparables"]["series"][medida]
    siglas = [p["central"] for p in config["comparables"]["productos"] if "central" in p]
    return {patron.format(sigla): sigla for sigla in siglas}


def _registrar(
    contenido: bytes, clave: str, nombre: str, url: str, crudos: Path, manifiesto: Path
) -> str:
    filas = descarga.leer_manifiesto(manifiesto)
    actual = descarga.vigentes(filas).get(clave)
    carpeta = crudos / "externas" / "banco_central"
    carpeta.mkdir(parents=True, exist_ok=True)
    parcial = carpeta / f"{nombre}.parcial"
    parcial.write_bytes(contenido)
    suma = descarga.sha256(parcial)
    final = carpeta / f"{suma[:12]}_{nombre}"
    parcial.replace(final)
    if actual and actual["sha256"] == suma:
        return "sin_cambios"
    filas.append(dict.fromkeys(descarga.CAMPOS, "") | {
        "clave": clave, "grupo": "externas", "url": url, "nombre": nombre,
        "ruta": final.relative_to(crudos).as_posix(), "bytes": str(len(contenido)),
        "fecha_descarga_utc": datetime.now(UTC).isoformat(timespec="seconds"), "sha256": suma,
    })  # fmt: skip
    descarga.guardar_manifiesto(manifiesto, filas)
    return "modificados" if actual else "nuevos"


def _rutas(claves: tuple[str, ...], crudos: Path, manifiesto: Path) -> dict[str, Path]:
    vigentes = descarga.vigentes(descarga.leer_manifiesto(manifiesto))
    rutas = {}
    for clave in claves:
        ruta = crudos / vigentes[clave]["ruta"] if clave in vigentes else None
        if ruta is None or not ruta.exists():
            raise ErrorExternas("Faltan las series externas: ejecuta make externas")
        rutas[clave] = ruta
    return rutas


def cargar(
    config: dict[str, Any], crudos: Path, manifiesto: Path
) -> tuple[list[tuple[int, int, float]], list[tuple[str, int, int, float]]]:
    """Precio mensual del cobre e índices trimestrales, ya descargados."""
    rutas = _rutas(("banco_mundial", "banco_central"), crudos, manifiesto)
    with rutas["banco_central"].open(encoding="utf-8", newline="") as archivo:
        central = [
            (f["serie"], int(f["anio"]), int(f["trimestre"]), float(f["valor"]))
            for f in csv.DictReader(archivo)
        ]
    return leer_precio(rutas["banco_mundial"], config["banco_mundial"]), central


def promedio_anual(
    precio: list[tuple[int, int, float]], inicio: int, final: int, ultimo_mes: int
) -> list[tuple[int, float]]:
    """Promedio simple de los meses de cada año.

    Si el último año está incompleto, se lleva el promedio anterior con la variación
    entre los mismos meses, igual que el índice encadenado de este proyecto.
    """
    valores = {(anio, mes): valor for anio, mes, valor in precio}

    def media(anio: int, meses: int) -> float:
        try:
            return statistics.fmean(valores[anio, mes] for mes in range(1, meses + 1))
        except KeyError as error:
            raise ErrorExternas(f"Banco Mundial: falta el precio de {error}") from error

    serie = [(anio, media(anio, 12)) for anio in range(inicio, final)]
    cambio = media(final, ultimo_mes) / media(final - 1, ultimo_mes)
    return [*serie, (final, serie[-1][1] * cambio)]


COLUMNAS_COMPARABLES = {
    "comparable": "VARCHAR", "fuente": "VARCHAR", "medida": "VARCHAR", "anio": "INTEGER",
    "valor": "DOUBLE",
}  # fmt: skip


def comparables(
    config: dict[str, Any], periodo: dict[str, Any], crudos: Path, manifiesto: Path
) -> list[tuple[str, str, str, int, float]]:
    """Series anuales que el tablero compara con cada producto."""
    medidas = tuple(config["comparables"]["paginas"])
    claves = ("banco_mundial", *(f"banco_central_{m}" for m in medidas))
    rutas = _rutas(claves, crudos, manifiesto)
    hoja = _leer_hoja(rutas["banco_mundial"], config["banco_mundial"]["hoja"])
    central: dict[tuple[str, str], list[tuple[int, float]]] = {}
    for medida in medidas:
        with rutas[f"banco_central_{medida}"].open(encoding="utf-8", newline="") as archivo:
            for f in csv.DictReader(archivo):
                valores = central.setdefault((medida, f["serie"]), [])
                valores.append((int(f["anio"]), float(f["valor"])))
    tramo = (periodo["anio_inicial"], periodo["anio_final"], periodo["ultimo_mes_anio_final"])
    filas = []
    for producto in config["comparables"]["productos"]:
        nombre = producto["nombre"]
        for medida in medidas if "central" in producto else ():
            if (medida, producto["central"]) not in central:
                raise ErrorExternas(f"Falta la serie de {nombre}: ejecuta make externas")
            for anio, valor in central[medida, producto["central"]]:
                filas.append((nombre, "Banco Central", medida, anio, valor))
        if "mundial" in producto:
            precio = _precio_de(hoja, producto["mundial"], producto["unidad"])
            for anio, valor in promedio_anual(precio, *tramo):
                filas.append((nombre, "Banco Mundial", "precio", anio, valor))
    return filas
