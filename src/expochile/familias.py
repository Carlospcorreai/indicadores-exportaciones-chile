"""Familias comparables de códigos para los eslabones con cambio de arancel.

Une los códigos vinculados por las tablas de correlación de Aduanas, en
cualquier dirección. La familia toma como nombre el menor de sus códigos nuevos
y solo se usa en el eslabón del cambio.
"""

from collections import defaultdict

import duckdb

Par = tuple[str, str]


def agrupar(pares: list[Par]) -> list[tuple[list[str], list[str]]]:
    """Grupos conexos de códigos: (antiguos, nuevos), ordenados."""
    padre: dict[tuple[int, str], tuple[int, str]] = {}

    def raiz(nodo: tuple[int, str]) -> tuple[int, str]:
        padre.setdefault(nodo, nodo)
        while padre[nodo] != nodo:
            padre[nodo] = padre[padre[nodo]]
            nodo = padre[nodo]
        return nodo

    for antiguo, nuevo in pares:
        padre[raiz((0, antiguo))] = raiz((1, nuevo))
    grupos: dict[tuple[int, str], tuple[list[str], list[str]]] = defaultdict(lambda: ([], []))
    for nodo in list(padre):
        grupos[raiz(nodo)][nodo[0]].append(nodo[1])
    return sorted((sorted(a), sorted(b)) for a, b in grupos.values())


def tipo(antiguos: list[str], nuevos: list[str]) -> str:
    return f"{'1' if len(antiguos) == 1 else 'n'} a {'1' if len(nuevos) == 1 else 'n'}"


def crear_tabla(con: duckdb.DuckDBPyConnection) -> None:
    """Tabla familias: eslabón, año, código, familia y tipo.

    Los códigos que no cambian no aparecen: conservan su propio código.
    """
    con.execute(
        "CREATE OR REPLACE TABLE familias "
        "(eslabon INTEGER, anio INTEGER, codigo VARCHAR, familia VARCHAR, tipo VARCHAR)"
    )
    pares: dict[int, list[Par]] = defaultdict(list)
    for eslabon, antiguo, nuevo in con.execute(
        """
        SELECT DISTINCT version_destino, codigo_origen, codigo_destino FROM correlacion_arancel
        WHERE codigo_origen IS NOT NULL AND codigo_destino IS NOT NULL ORDER BY ALL
        """
    ).fetchall():
        pares[eslabon].append((antiguo, nuevo))
    filas = [
        (eslabon, anio, codigo, nuevos[0], tipo(antiguos, nuevos))
        for eslabon, lista in pares.items()
        for antiguos, nuevos in agrupar(lista)
        if antiguos != nuevos or len(antiguos) > 1
        for anio, codigos in ((eslabon - 1, antiguos), (eslabon, nuevos))
        for codigo in codigos
    ]
    if filas:
        con.executemany("INSERT INTO familias VALUES (?, ?, ?, ?, ?)", filas)
