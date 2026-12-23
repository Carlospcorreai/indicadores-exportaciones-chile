"""Lee los enlaces de las páginas de Aduanas y reconoce cada archivo."""

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit


class ErrorEnlaces(RuntimeError):
    """La página no tiene los enlaces esperados."""


@dataclass(frozen=True)
class Recurso:
    clave: str
    grupo: str
    anio: int | None
    url: str

    @property
    def nombre(self) -> str:
        return nombre_archivo(self.url)


class _LectorEnlaces(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.enlaces: list[tuple[str, str]] = []
        self._href: str | None = None
        self._texto = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._texto = ""

    def handle_data(self, data: str) -> None:
        self._texto += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href:
            self.enlaces.append((self._href, self._texto))
            self._href = None


def nombre_archivo(url: str) -> str:
    return unquote(urlsplit(url).path).rsplit("/", 1)[-1]


def leer_enlaces(html: str, url_pagina: str) -> dict[str, str]:
    """Devuelve {url: texto}.

    La página reparte a veces un texto entre varios enlaces a la misma URL
    ("201" y "9"), así que se unen. También conserva enlaces a versiones
    antiguas cuyo texto visible es solo un paréntesis: se descartan.
    """
    lector = _LectorEnlaces()
    lector.feed(html)
    textos: dict[str, str] = {}
    for href, texto in lector.enlaces:
        url = urljoin(url_pagina, href.strip())
        textos[url] = textos.get(url, "") + texto
    limpios = {url: " ".join(texto.split()) for url, texto in textos.items()}
    return {u: t for u, t in limpios.items() if any(c.isalnum() for c in t)}


def hay_anio_nuevo(
    enlaces: dict[str, dict[str, str]], reglas: list[dict[str, Any]], anio_final: int
) -> bool:
    """Indica si la página ya ofrece las salidas del año siguiente al último configurado."""
    return any(
        texto == str(anio_final + 1)
        and re.search(regla["patron"], nombre_archivo(url), re.IGNORECASE)
        for regla in reglas
        if regla["clave"] == "salidas"
        for url, texto in enlaces[regla["pagina"]].items()
    )


def seleccionar(
    enlaces: dict[str, dict[str, str]],
    reglas: list[dict[str, Any]],
    anio_final: int,
    host: str,
) -> list[Recurso]:
    """Aplica las reglas de config/fuentes.toml a los enlaces de cada página."""
    recursos: list[Recurso] = []
    errores: list[str] = []
    for regla in reglas:
        patron = re.compile(regla["patron"], re.IGNORECASE)
        candidatos = {
            url: texto
            for url, texto in enlaces[regla["pagina"]].items()
            if patron.search(nombre_archivo(url))
        }
        if regla["por_anio"]:
            esperados: list[int | None] = list(range(regla["desde"], anio_final + 1))
        else:
            esperados = [None]
        for anio in esperados:
            clave = regla["clave"] if anio is None else f"{regla['clave']}_{anio}"
            urls = [u for u, t in candidatos.items() if anio is None or t == str(anio)]
            if len(urls) != 1:
                detalle = "ninguno" if not urls else ", ".join(map(nombre_archivo, urls))
                errores.append(f"{clave}: se esperaba un enlace y hay {len(urls)} ({detalle})")
                continue
            partes = urlsplit(urls[0])
            if partes.scheme != "https" or partes.hostname != host:
                errores.append(f"{clave}: enlace fuera de https://{host}: {urls[0]}")
                continue
            if not re.fullmatch(r"[\w.\-]+", nombre_archivo(urls[0])):
                errores.append(f"{clave}: nombre de archivo no admitido: {urls[0]}")
                continue
            recursos.append(Recurso(clave, regla["grupo"], anio, urls[0]))
    if errores:
        raise ErrorEnlaces("Enlaces no reconocidos: " + "; ".join(errores))
    return recursos
