"""Conexión de DuckDB con las tablas limpias, y ejecución de los SQL."""

import csv
import os
import tempfile
import tomllib
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import duckdb

from expochile import familias

SQL = Path(__file__).resolve().parents[2] / "sql"
MAXIMO_CSV = 1_000_000
PROCESOS = 4
# Un hilo por proceso: el orden de las sumas no cambia y el resultado se repite.
UN_HILO = {"threads": 1, "memory_limit": "1GB"}


@contextmanager
def conectar(
    parametros: dict[str, Any],
    salidas: Sequence[Path],
    referencias: Path,
    ajustes: dict[str, Any] | None = None,
) -> Iterator[duckdb.DuckDBPyConnection]:
    """Registra las salidas de los años pedidos, las referencias y exportaciones."""
    with duckdb.connect(config=ajustes or {}) as con:
        con.read_parquet([str(ruta) for ruta in salidas]).create_view("salidas")
        for ruta in sorted(referencias.glob("*.parquet")):
            con.read_parquet(str(ruta)).create_view(ruta.stem)
        con.execute("CREATE TABLE tipos_exportacion (tipo VARCHAR)")
        tipos = [(tipo,) for tipo in parametros["exportaciones"]["tipos_operacion"]]
        con.executemany("INSERT INTO tipos_exportacion VALUES (?)", tipos)
        con.execute(leer_sql("exportaciones"))
        familias.crear_tabla(con)
        yield con


def leer_sql(nombre: str) -> str:
    return (SQL / f"{nombre}.sql").read_text(encoding="utf-8")


def guardar(con: duckdb.DuckDBPyConnection, consulta: str, destino: Path, nombre: str) -> int:
    """Escribe el resultado en Parquet y CSV, y devuelve la cantidad de filas.

    Las tablas de más de un millón de filas quedan solo en Parquet.
    """
    destino.mkdir(parents=True, exist_ok=True)
    con.execute(f"CREATE OR REPLACE TEMP TABLE resultado AS {consulta.strip().rstrip(';')}")
    filas = int(con.execute("SELECT count(*) FROM resultado").fetchall()[0][0])
    for extension in ("parquet", "csv") if filas <= MAXIMO_CSV else ("parquet",):
        parcial = destino / f"{nombre}.{extension}.parcial"
        tabla = con.table("resultado")
        if extension == "parquet":
            tabla.write_parquet(str(parcial))
        else:
            tabla.write_csv(str(parcial))
        os.replace(parcial, destino / f"{nombre}.{extension}")
    return filas


def cargar_capitulos_c(ruta: Path) -> list[str]:
    with ruta.open("rb") as archivo:
        return list(tomllib.load(archivo)["capitulos"])


def guardar_filas(
    con: duckdb.DuckDBPyConnection,
    columnas: dict[str, str],
    filas: Sequence[tuple[Any, ...]],
    destino: Path,
    nombre: str,
) -> None:
    """Guarda registros calculados en Python. Pasa por un CSV: es mucho más rápido."""
    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "filas.csv"
        with ruta.open("w", encoding="utf-8", newline="") as archivo:
            escritor = csv.writer(archivo)
            escritor.writerow(columnas)
            escritor.writerows(filas)
        con.read_csv(str(ruta), header=True, columns=columnas).create_view("filas", replace=True)
        guardar(con, "SELECT * FROM filas", destino, nombre)
