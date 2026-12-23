"""Datos sintéticos con la forma de las tablas limpias."""

import csv
from collections.abc import Callable
from pathlib import Path
from typing import Any

import duckdb
import pytest

from expochile import atipicos, base, celdas, cli, configuracion, limpieza

CORRELACION = [
    (2017, 2022, "74031100", "74031100"),
    (2017, 2022, "08061010", "08061010"),
    # Un código que se divide, uno que cambia de número y dos que se unen.
    (2017, 2022, "22042100", "22042168"),
    (2017, 2022, "22042100", "22042169"),
    (2017, 2022, "28369120", "28369130"),
    (2017, 2022, "44123910", "44123900"),
    (2017, 2022, "44123990", "44123900"),
]
COLUMNAS = [*limpieza.DIMENSIONES, *limpieza.MEDIDAS]
CLASIFICADOR = [
    ("74031100", "Cobre"),
    ("26030000", "Minerales de cobre y sus concentrados"),
    ("74020011", "Cobre"),
    ("28369130", "Litio"),
    ("08061010", "Uvas"),
    ("22042168", "Vinos"),
    ("84749090", "Resto No minería"),
]


def fila(anio: int, mes: int, codigo: str | None, pais: str, fob: float | None,
         cantidad: float | None, unidad: str = "6", **otros: Any) -> dict[str, Any]:  # fmt: skip
    datos: dict[str, Any] = dict.fromkeys(COLUMNAS)
    datos |= {
        "anio": anio, "mes": mes, "codigo": codigo, "pais": pais, "fob": fob,
        "fob_original": fob, "cantidad": cantidad, "peso_bruto": cantidad,
        "unidad": unidad, "tipo_operacion": "200",
    }  # fmt: skip
    return datos | otros


@pytest.fixture(scope="session")
def parametros() -> dict[str, Any]:
    return configuracion.cargar()


@pytest.fixture
def conexion(tmp_path: Path, parametros: dict[str, Any]) -> Any:
    """Función que abre una conexión con las filas pedidas.

    Con marcar=True aplica la regla de registros atípicos.
    """
    abiertas = []

    def abrir(filas: list[dict[str, Any]], marcar: bool = False) -> duckdb.DuckDBPyConnection:
        referencias = tmp_path / "referencias"
        referencias.mkdir(exist_ok=True)
        ruta = tmp_path / "salidas.csv"
        with ruta.open("w", encoding="utf-8", newline="") as archivo:
            escritor = csv.DictWriter(archivo, COLUMNAS)
            escritor.writeheader()
            escritor.writerows(filas)
        tipos = dict.fromkeys(COLUMNAS, "VARCHAR") | dict.fromkeys(limpieza.MEDIDAS, "DOUBLE")
        tipos |= {"anio": "INTEGER", "mes": "INTEGER"}
        with duckdb.connect() as con:
            con.read_csv(str(ruta), header=True, columns=tipos).write_parquet(
                str(tmp_path / "salidas.parquet")
            )
            for tabla in ("dim_pais", "dim_region", "dim_aduana", "dim_via_transporte"):
                con.sql("SELECT '1' AS codigo, 'Uno' AS nombre").write_parquet(
                    str(referencias / f"{tabla}.parquet")
                )
            con.execute(
                "CREATE TABLE c (version_origen INTEGER, version_destino INTEGER, "
                "codigo_origen VARCHAR, codigo_destino VARCHAR)"
            )
            con.executemany("INSERT INTO c VALUES (?, ?, ?, ?)", CORRELACION)
            con.table("c").write_parquet(str(referencias / "correlacion_arancel.parquet"))
            con.execute("CREATE TABLE p (version INTEGER, codigo VARCHAR, nivel_2 VARCHAR, "
                "nivel_1 VARCHAR)")
            con.executemany(
                "INSERT INTO p VALUES (?, ?, ?, 'Sector')",
                [(v, c, n) for v in (2012, 2017, 2022) for c, n in CLASIFICADOR],
            )
            con.table("p").write_parquet(str(referencias / "dim_producto.parquet"))
        rutas, limites = [tmp_path / "salidas.parquet"], tmp_path / "limites.parquet"
        capitulos = base.cargar_capitulos_c(cli.GRUPO_C)
        if marcar:
            with base.conectar(parametros, rutas, referencias) as previa:
                celdas.preparar(previa, parametros, capitulos)
                atipicos.calcular_limites(previa, limites)
        contexto = base.conectar(
            parametros, rutas, referencias, limites=limites if marcar else None
        )
        con = contexto.__enter__()
        abiertas.append(contexto)
        celdas.preparar(con, parametros, capitulos)
        return con

    yield abrir
    for contexto in abiertas:
        contexto.__exit__(None, None, None)


Abrir = Callable[..., duckdb.DuckDBPyConnection]
