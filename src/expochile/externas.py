"""Descarga y lee las series externas de contraste (config/externas.toml)."""

import csv
import io
import re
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
            elif any(re.fullmatch(r"I\.\d{4}", c) for c in self._celdas):
                self.encabezado = self._celdas


def leer_cuadro(html: str, series: dict[str, str]) -> list[tuple[str, int, int, float]]:
    """Serie, año, trimestre y valor de un cuadro del Banco Central."""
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
            if partes := re.fullmatch(r"(I|II|III|IV)\.(\d{4})", periodo):
                valor = float(texto.replace(".", "").replace(",", "."))
                registros.append((nombre, int(partes[2]), TRIMESTRES[partes[1]], valor))
    return registros


def leer_precio(ruta: Path, config: dict[str, Any]) -> list[tuple[int, int, float]]:
    """Año, mes y precio mensual, desde la planilla del Banco Mundial."""
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    filas = list(libro[config["hoja"]].iter_rows(values_only=True))
    libro.close()
    for numero, fila in enumerate(filas[:-1]):
        if config["columna"] in fila:
            columna = fila.index(config["columna"])
            if filas[numero + 1][columna] != config["unidad"]:
                raise ErrorExternas("Banco Mundial: cambió la unidad del cobre")
            break
    else:
        raise ErrorExternas("Banco Mundial: no está la columna del cobre")
    registros = []
    for fila in filas[numero + 2 :]:
        partes = re.fullmatch(r"(\d{4})M(\d{2})", str(fila[0]))
        if partes and isinstance(fila[columna], int | float):
            registros.append((int(partes[1]), int(partes[2]), float(fila[columna])))
    return registros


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
    estado = _registrar(texto.getvalue().encode(), central["pagina"], crudos, manifiesto)
    cuenta[estado] += 1
    return cuenta


def _registrar(contenido: bytes, url: str, crudos: Path, manifiesto: Path) -> str:
    filas = descarga.leer_manifiesto(manifiesto)
    actual = descarga.vigentes(filas).get("banco_central")
    carpeta = crudos / "externas" / "banco_central"
    carpeta.mkdir(parents=True, exist_ok=True)
    parcial = carpeta / "precios.csv.parcial"
    parcial.write_bytes(contenido)
    suma = descarga.sha256(parcial)
    final = carpeta / f"{suma[:12]}_precios.csv"
    parcial.replace(final)
    if actual and actual["sha256"] == suma:
        return "sin_cambios"
    filas.append(dict.fromkeys(descarga.CAMPOS, "") | {
        "clave": "banco_central", "grupo": "externas", "url": url, "nombre": "precios.csv",
        "ruta": final.relative_to(crudos).as_posix(), "bytes": str(len(contenido)),
        "fecha_descarga_utc": datetime.now(UTC).isoformat(timespec="seconds"), "sha256": suma,
    })  # fmt: skip
    descarga.guardar_manifiesto(manifiesto, filas)
    return "modificados" if actual else "nuevos"


def cargar(
    config: dict[str, Any], crudos: Path, manifiesto: Path
) -> tuple[list[tuple[int, int, float]], list[tuple[str, int, int, float]]]:
    """Precio mensual del cobre e índices trimestrales, ya descargados."""
    vigentes = descarga.vigentes(descarga.leer_manifiesto(manifiesto))
    rutas = {}
    for clave in ("banco_mundial", "banco_central"):
        ruta = crudos / vigentes[clave]["ruta"] if clave in vigentes else None
        if ruta is None or not ruta.exists():
            raise ErrorExternas("Faltan las series externas: ejecuta make externas")
        rutas[clave] = ruta
    with rutas["banco_central"].open(encoding="utf-8", newline="") as archivo:
        central = [
            (f["serie"], int(f["anio"]), int(f["trimestre"]), float(f["valor"]))
            for f in csv.DictReader(archivo)
        ]
    return leer_precio(rutas["banco_mundial"], config["banco_mundial"]), central
