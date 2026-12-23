"""Conexión de DuckDB con las tablas limpias, y ejecución de los SQL."""

import os
import tomllib
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import duckdb

from expochile import familias

SQL = Path(__file__).resolve().parents[2] / "sql"
MAXIMO_CSV = 1_000_000


@contextmanager
def conectar(
    parametros: dict[str, Any], salidas: Sequence[Path], referencias: Path
) -> Iterator[duckdb.DuckDBPyConnection]:
    """Registra las salidas de los años pedidos, las referencias y exportaciones."""
    with duckdb.connect() as con:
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
