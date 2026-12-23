"""Descarga los archivos de Aduanas y los registra en manifest/descargas.csv."""

import csv
import hashlib
import http.client
import os
import ssl
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import Any

from expochile.enlaces import Recurso, hay_anio_nuevo, leer_enlaces, seleccionar

CAMPOS = [
    "clave", "grupo", "anio", "url", "nombre", "ruta", "fecha_descarga_utc",
    "bytes", "sha256", "last_modified", "etag",
]  # fmt: skip
AGENTE = "expochile/0.1"
INTENTOS = 4
ESPERA_S = 2.0
TIEMPO_MAX_S = 60
RAICES_MACOS = "/System/Library/Keychains/SystemRootCertificates.keychain"
FIRMAS = {".zip": b"PK\x03\x04", ".xlsx": b"PK\x03\x04", ".rar": b"Rar!"}

Fila = dict[str, str]


class ErrorDescarga(RuntimeError):
    """No se pudo obtener un archivo completo y válido."""


def cargar_fuentes(ruta: Path) -> dict[str, Any]:
    with ruta.open("rb") as archivo:
        return tomllib.load(archivo)


def leer_manifiesto(ruta: Path) -> list[Fila]:
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8", newline="") as archivo:
        return list(csv.DictReader(archivo))


def vigentes(filas: list[Fila]) -> dict[str, Fila]:
    """Última versión registrada de cada archivo."""
    return {fila["clave"]: fila for fila in filas}


def sha256(ruta: Path) -> str:
    with ruta.open("rb") as archivo:
        return hashlib.file_digest(archivo, "sha256").hexdigest()


def rutas_vigentes(manifiesto: Path, crudos: Path) -> dict[str, Path]:
    """Ruta local de la última versión de cada archivo."""
    rutas = {c: crudos / f["ruta"] for c, f in vigentes(leer_manifiesto(manifiesto)).items()}
    faltan = [clave for clave, ruta in rutas.items() if not ruta.exists()]
    if faltan or not rutas:
        raise ErrorDescarga(f"Faltan archivos ({len(faltan)}): ejecuta make descargar")
    return rutas


@cache
def _contexto() -> ssl.SSLContext:
    """Verificación normal de certificados, más las raíces propias de macOS.

    El archivo que usa Python en macOS no trae todas las raíces del sistema.
    """
    contexto = ssl.create_default_context()
    if sys.platform == "darwin":
        raices = subprocess.run(
            ["/usr/bin/security", "find-certificate", "-a", "-p", RAICES_MACOS],
            capture_output=True, text=True, check=True,
        )  # fmt: skip
        contexto.load_verify_locations(cadata=raices.stdout)
    return contexto


def _abrir(url: str, metodo: str = "GET") -> Any:
    """Abre la URL con reintentos ante fallas de red o del servidor."""
    pedido = urllib.request.Request(url, method=metodo, headers={"User-Agent": AGENTE})
    for intento in range(1, INTENTOS + 1):
        try:
            return urllib.request.urlopen(pedido, timeout=TIEMPO_MAX_S, context=_contexto())
        except urllib.error.HTTPError as error:
            if error.code < 500 or intento == INTENTOS:
                raise ErrorDescarga(f"{url}: HTTP {error.code}") from error
        except OSError as error:
            if intento == INTENTOS:
                raise ErrorDescarga(f"{url}: {error}") from error
        time.sleep(ESPERA_S * intento)
    raise AssertionError("inalcanzable")


def leer_pagina(url: str) -> str:
    with _abrir(url) as respuesta:
        return respuesta.read().decode("utf-8", errors="replace")


def _encabezados(url: str) -> Fila:
    with _abrir(url, "HEAD") as respuesta:
        return _metadatos(respuesta)


def _metadatos(respuesta: Any) -> Fila:
    return {
        "bytes": respuesta.headers.get("Content-Length") or "",
        "last_modified": respuesta.headers.get("Last-Modified") or "",
        "etag": respuesta.headers.get("ETag") or "",
    }


def _bajar(recurso: Recurso, crudos: Path) -> Fila:
    """Descarga a un archivo parcial y lo renombra solo si llegó completo."""
    carpeta = crudos / recurso.grupo / recurso.clave
    carpeta.mkdir(parents=True, exist_ok=True)
    parcial = carpeta / f"{recurso.nombre}.parcial"
    try:
        for intento in range(1, INTENTOS + 1):
            try:
                with _abrir(recurso.url) as respuesta, parcial.open("wb") as destino:
                    meta = _metadatos(respuesta)
                    while bloque := respuesta.read(1 << 20):
                        destino.write(bloque)
                problema = _problema(parcial, recurso.nombre, meta["bytes"])
            except (OSError, http.client.HTTPException) as error:
                problema = str(error)
            if not problema:
                break
            if intento == INTENTOS:
                raise ErrorDescarga(f"{recurso.clave}: {problema}")
            time.sleep(ESPERA_S * intento)
        suma = sha256(parcial)
        final = carpeta / f"{suma[:12]}_{recurso.nombre}"
        meta["bytes"] = str(parcial.stat().st_size)
        os.replace(parcial, final)
    finally:
        parcial.unlink(missing_ok=True)
    return {
        "clave": recurso.clave,
        "grupo": recurso.grupo,
        "anio": "" if recurso.anio is None else str(recurso.anio),
        "url": recurso.url,
        "nombre": recurso.nombre,
        "ruta": final.relative_to(crudos).as_posix(),
        "fecha_descarga_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "sha256": suma,
        **meta,
    }


def _problema(ruta: Path, nombre: str, esperado: str) -> str:
    recibido = ruta.stat().st_size
    if esperado and int(esperado) != recibido:
        return f"descarga incompleta ({recibido} de {esperado} bytes)"
    with ruta.open("rb") as archivo:
        inicio = archivo.read(512)
    firma = FIRMAS.get(Path(nombre).suffix.lower())
    if firma and not inicio.startswith(firma):
        return "el contenido no corresponde a la extensión del archivo"
    if not firma and (not inicio or inicio.lstrip().startswith(b"<")):
        return "se recibió una página web o un archivo vacío"
    return ""


def guardar_manifiesto(ruta: Path, filas: list[Fila]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    with temporal.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, CAMPOS, lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)
    os.replace(temporal, ruta)


def buscar_recursos(fuentes: dict[str, Any], anio_final: int) -> list[Recurso]:
    enlaces = {
        nombre: leer_enlaces(leer_pagina(url), url)
        for nombre, url in fuentes["paginas"].items()
    }
    if hay_anio_nuevo(enlaces, fuentes["reglas"], anio_final):
        print(f"AVISO: Aduanas ya publica {anio_final + 1}; la configuración llega a {anio_final}")
    return seleccionar(enlaces, fuentes["reglas"], anio_final, fuentes["host"])


def actualizar(
    recursos: list[Recurso],
    crudos: Path,
    manifiesto: Path,
    informar: Callable[[str], None] = print,
) -> dict[str, int]:
    """Descarga lo nuevo o modificado. Nunca borra ni reemplaza otra versión."""
    filas = leer_manifiesto(manifiesto)
    cuenta = {"sin_cambios": 0, "nuevos": 0, "recuperados": 0, "modificados": 0}
    # Solo encabezados: cuatro consultas a la vez. Las descargas van de a una.
    with ThreadPoolExecutor(max_workers=4) as grupo:
        remotos = list(grupo.map(lambda r: _encabezados(r.url), recursos))

    for recurso, remoto in zip(recursos, remotos, strict=True):
        actual = vigentes(filas).get(recurso.clave)
        local = crudos / actual["ruta"] if actual else None
        integro = bool(local and local.exists() and sha256(local) == actual["sha256"])
        if local and local.exists() and not integro:
            raise ErrorDescarga(
                f"{local} no coincide con el SHA-256 del manifiesto. "
                "Revísalo o muévelo antes de continuar."
            )
        if integro and _igual_en_el_sitio(actual, recurso.url, remoto):
            cuenta["sin_cambios"] += 1
            continue
        nueva = _bajar(recurso, crudos)
        if actual and nueva["sha256"] == actual["sha256"]:
            # Mismo contenido: se conserva la fecha original y se actualiza el resto.
            for campo in ("url", "nombre", "ruta", "last_modified", "etag"):
                actual[campo] = nueva[campo]
            estado = "sin_cambios" if integro else "recuperados"
        else:
            filas.append(nueva)
            estado = "modificados" if actual else "nuevos"
            if actual:
                informar(f"AVISO: {recurso.clave} cambió en el sitio de origen")
        cuenta[estado] += 1
        guardar_manifiesto(manifiesto, filas)
        informar(f"{recurso.clave}: {recurso.nombre} ({int(nueva['bytes']) / 1e6:.1f} MB)")
    return cuenta


def _igual_en_el_sitio(actual: Fila, url: str, remoto: Fila) -> bool:
    if actual["url"] != url or not (remoto["etag"] or remoto["last_modified"]):
        return False
    return all(actual[campo] == remoto[campo] for campo in remoto)
