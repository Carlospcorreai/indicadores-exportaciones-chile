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


def crear_directa(con: duckdb.DuckDBPyConnection, anterior: int, actual: int) -> None:
    """Familias que comparan dos años con todos los cambios de arancel entre ellos.

    Une las correlaciones de cada versión: un código intermedio puede vincular
    códigos antiguos y nuevos que ninguna tabla relaciona de forma directa.
    """
    versiones = con.execute(
        "SELECT version_arancel($1), version_arancel($2)", [anterior, actual]
    ).fetchall()[0]
    pares = con.execute(
        """
        SELECT DISTINCT version_origen, version_destino, codigo_origen, codigo_destino
        FROM correlacion_arancel
        WHERE codigo_origen IS NOT NULL AND codigo_destino IS NOT NULL ORDER BY ALL
        """
    ).fetchall()

    def nodo(version: int, codigo: str) -> str:
        etapa = {versiones[0]: "antes", versiones[1]: "despues"}.get(version, "medio")
        return f"{etapa}:{codigo}"

    # agrupar() trabaja con dos lados; aquí todos los nodos van en ambos.
    enlaces = [(nodo(o, a), nodo(d, b)) for o, d, a, b in pares]
    enlaces += [(n, n) for n in sorted({n for par in enlaces for n in par})]
    filas = []
    for nodos, _ in agrupar(enlaces):
        antiguos = [n.split(":")[1] for n in nodos if n.startswith("antes:")]
        nuevos = [n.split(":")[1] for n in nodos if n.startswith("despues:")]
        if not antiguos or not nuevos or (antiguos == nuevos and len(antiguos) == 1):
            continue
        clase = tipo(antiguos, nuevos)
        filas += [(actual, anterior, c, nuevos[0], clase) for c in antiguos]
        filas += [(actual, actual, c, nuevos[0], clase) for c in nuevos]
    con.execute("DELETE FROM familias WHERE eslabon = $1", [actual])
    if filas:
        con.executemany("INSERT INTO familias VALUES (?, ?, ?, ?, ?)", filas)
