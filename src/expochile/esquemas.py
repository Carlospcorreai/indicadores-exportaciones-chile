"""Reconoce las columnas de los archivos anuales."""

import csv
import subprocess
import tomllib
from pathlib import Path
from typing import IO, Any


class ErrorEsquema(RuntimeError):
    """El archivo no tiene una estructura conocida."""


def cargar(ruta: Path) -> dict[str, Any]:
    with ruta.open("rb") as archivo:
        return tomllib.load(archivo)


def miembro_csv(ruta: Path) -> str:
    """Nombre del único CSV que debe contener el comprimido."""
    salida = subprocess.run(["bsdtar", "-tf", ruta], capture_output=True, check=False)
    if salida.returncode:
        raise ErrorEsquema(f"{ruta.name}: {salida.stderr.decode(errors='replace').strip()}")
    miembros = salida.stdout.decode("utf-8", errors="replace").splitlines()
    if len(miembros) != 1 or not miembros[0].lower().endswith(".csv"):
        raise ErrorEsquema(f"{ruta.name}: se esperaba un solo CSV y contiene {miembros}")
    return miembros[0]


def leer_encabezado(ruta: Path, formato: dict[str, str]) -> list[str]:
    """Primera línea del CSV, sin extraer el comprimido en disco."""
    if ruta.suffix.lower() == ".csv":
        with ruta.open("rb") as archivo:
            return _separar(archivo, ruta, formato)
    miembro_csv(ruta)
    with subprocess.Popen(
        ["bsdtar", "-xOf", ruta], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ) as proceso:
        assert proceso.stdout is not None
        try:
            return _separar(proceso.stdout, ruta, formato)
        finally:
            proceso.kill()


def _separar(flujo: IO[bytes], ruta: Path, formato: dict[str, str]) -> list[str]:
    linea = flujo.readline(10_000).decode(formato["codificacion"]).strip()
    if not linea:
        raise ErrorEsquema(f"{ruta.name}: archivo vacío")
    return next(csv.reader([linea], delimiter=formato["separador"]))


def identificar(encabezado: list[str], esquemas: dict[str, list[str]], nombre: str) -> str:
    """Nombre del esquema con las mismas columnas, en cualquier orden."""
    for esquema, columnas in esquemas.items():
        if sorted(encabezado) == sorted(columnas):
            return esquema
    conocidas = {c for columnas in esquemas.values() for c in columnas}
    nuevas = [c for c in encabezado if c not in conocidas]
    raise ErrorEsquema(
        f"{nombre}: columnas no reconocidas. Nuevas: {nuevas or 'ninguna'}; "
        f"total: {len(encabezado)}"
    )
