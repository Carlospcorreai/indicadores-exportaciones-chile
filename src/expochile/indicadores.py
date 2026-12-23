"""Calcula los indicadores básicos, cada uno con su archivo en sql/."""

from pathlib import Path

import duckdb

from expochile.base import guardar, leer_sql

INDICADORES = [
    "resumen_anual",
    "valor_peso",
    "variacion_12_meses",
    "valor_unitario",
    "cobre_no_cobre",
    "participacion",
    "concentracion",
    "nuevos_discontinuados",
    "provisorios",
    "tablero_fob",
]


def calcular(con: duckdb.DuckDBPyConnection, destino: Path) -> dict[str, int]:
    return {nombre: guardar(con, leer_sql(nombre), destino, nombre) for nombre in INDICADORES}
