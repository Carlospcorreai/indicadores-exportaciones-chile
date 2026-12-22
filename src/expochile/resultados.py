"""Aplica el IVU a las celdas: subíndices, descomposición y sensibilidad."""

import math
from typing import Any

import duckdb

from expochile import celdas
from expochile.ivu import Celda, Indice, descomponer, fisher

# Subíndice: condición sobre las celdas.
COBRE = "grupo <> 'No cobre'"
SUBINDICES = {
    "Cobre refinado": "grupo = 'Cobre refinado'",
    "Concentrados de cobre": "grupo = 'Concentrados de cobre'",
    "Otro cobre": "grupo = 'Otro cobre'",
    "Total cobre": COBRE,
    "No cobre": "grupo = 'No cobre'",
    "Total": "true",
}
VARIANTES = {
    "principal": "true",
    "sin grupo B": "homogeneidad = 'A'",
    "sin atípicos": "NOT atipico",
}
PRODUCTOS_COBRE = {
    "Cátodos": "codigo = '74031100'",
    "Concentrados": "codigo = '26030000'",
    "Sin refinar": "starts_with(codigo, '7402')",
    "Total cobre": COBRE,
}
PRODUCTO_LITIO = {"Litio": "categoria = 'Litio'"}
ARCHIVO = "SELECT * FROM exportaciones"
SIN_AJUSTES = "SELECT * REPLACE (fob_original AS fob) FROM exportaciones"
REVISADO = """
SELECT e.* REPLACE (
    e.fob * coalesce(f.factor_fob, 1) AS fob,
    e.cantidad * coalesce(f.factor_peso, 1) AS cantidad,
    e.peso_bruto * coalesce(f.factor_peso, 1) AS peso_bruto
)
FROM exportaciones AS e
LEFT JOIN factores AS f
    ON f.anio = e.anio AND f.codigo = e.codigo AND (f.mes = e.mes OR f.mes IS NULL)
"""
Filas = list[tuple[Any, ...]]


def _pareadas(con: duckdb.DuckDBPyConnection, condicion: str) -> list[Celda]:
    consulta = (
        "SELECT v0, v1, q0, q1 FROM celdas_clasificadas "
        f"WHERE estado = 'pareada' AND ({condicion}) ORDER BY codigo, pais, periodo"
    )
    return [Celda(*fila) for fila in con.execute(consulta).fetchall()]


def indices(con: duckdb.DuckDBPyConnection) -> Filas:
    """Un registro por subíndice y variante, con su cobertura."""
    registros: Filas = []
    for subindice, condicion in SUBINDICES.items():
        bienes = con.execute(
            "SELECT sum(v0), sum(v1) FROM celdas_clasificadas "
            f"WHERE coalesce(motivo, '') <> 'servicio' AND ({condicion})"
        ).fetchall()[0]
        for variante, filtro in VARIANTES.items():
            grupo = _pareadas(con, f"({condicion}) AND ({filtro})")
            indice = fisher(grupo)
            cobertura = [
                math.fsum(c[i] for c in grupo) / total for i, total in enumerate(bienes)
            ]
            registros.append(
                (subindice, variante, *indice, indice.laspeyres / indice.paasche, len(grupo),
                 *cobertura)
            )  # fmt: skip
    return registros


COLUMNAS_INDICES = {
    "subindice": "VARCHAR", "variante": "VARCHAR", "laspeyres": "DOUBLE", "paasche": "DOUBLE",
    "fisher": "DOUBLE", "indice_cantidad": "DOUBLE", "indice_valor": "DOUBLE",
    "laspeyres_paasche": "DOUBLE", "celdas": "INTEGER", "cobertura_anterior": "DOUBLE",
    "cobertura_actual": "DOUBLE",
}  # fmt: skip


def descomposicion(con: duckdb.DuckDBPyConnection) -> Filas:
    """Las cinco partes de la variación del valor, en dólares.

    En las variantes, las celdas excluidas pasan a "no descomponible".
    """
    registros: Filas = []
    for subindice, condicion in SUBINDICES.items():
        for variante, filtro in VARIANTES.items():
            efectos = descomponer(_pareadas(con, f"({condicion}) AND ({filtro})"))
            total, nuevos, sin_celda, no_descomponible, v0, v1 = con.execute(
                f"""
                WITH c AS (
                    SELECT *, coalesce(v1, 0) - coalesce(v0, 0) AS d
                    FROM celdas_clasificadas WHERE {condicion}
                )
                SELECT sum(d),
                    coalesce(sum(d) FILTER (estado = 'nuevo o discontinuado'), 0),
                    coalesce(sum(d) FILTER (estado = 'sin celda comparable'), 0),
                    coalesce(sum(d) FILTER (
                        estado = 'no descomponible' OR (estado = 'pareada' AND NOT ({filtro}))
                    ), 0),
                    sum(v0), sum(v1)
                FROM c
                """
            ).fetchall()[0]
            partes = (*efectos, nuevos, sin_celda, no_descomponible)
            if not math.isclose(math.fsum(partes), total, abs_tol=1):
                raise AssertionError(f"{subindice}, {variante}: las partes no suman la variación")
            registros.append((subindice, variante, v0, v1, total, *partes))
    return registros


COLUMNAS_DESCOMPOSICION = {
    "subindice": "VARCHAR", "variante": "VARCHAR", "fob_anterior": "DOUBLE",
    "fob_actual": "DOUBLE", "variacion": "DOUBLE", "efecto_valor_unitario": "DOUBLE",
    "efecto_cantidad": "DOUBLE", "nuevos_discontinuados": "DOUBLE",
    "sin_celda_comparable": "DOUBLE", "no_descomponible": "DOUBLE",
}  # fmt: skip


def cargar_factores(con: duckdb.DuckDBPyConnection, frecuencia: str) -> None:
    """Razón entre la tabla oficial y el archivo, por código y año o mes."""
    mes = "mes" if frecuencia == "mensual" else "CAST(NULL AS INTEGER)"
    con.execute(
        f"""
        CREATE OR REPLACE TABLE factores AS
        WITH a AS (
            SELECT anio, {mes} AS mes, codigo, sum(fob) AS fob, sum(peso_bruto) AS peso
            FROM exportaciones GROUP BY ALL
        ), o AS (
            SELECT anio, mes, concepto AS codigo,
                sum(valor) FILTER (medida = 'monto') AS fob,
                sum(valor) FILTER (medida = 'peso') AS peso
            FROM oficial_codigo WHERE frecuencia = '{frecuencia}' GROUP BY ALL
        )
        SELECT a.anio, a.mes, a.codigo,
            CASE WHEN a.fob > 0 AND o.fob > 0 THEN o.fob / a.fob ELSE 1 END AS factor_fob,
            CASE WHEN a.peso > 0 AND o.peso > 0 THEN o.peso / a.peso ELSE 1 END AS factor_peso
        FROM a JOIN o
            ON o.anio = a.anio AND o.codigo = a.codigo AND o.mes IS NOT DISTINCT FROM a.mes
        """
    )


def sensibilidad(
    con: duckdb.DuckDBPyConnection, anio: int, frecuencia: str, con_litio: bool
) -> Filas:
    """Fisher con el archivo, con las cifras revisadas y sin ajustes.

    mes = 0 corresponde al año completo.
    """
    cargar_factores(con, frecuencia)
    productos = PRODUCTOS_COBRE | (PRODUCTO_LITIO if con_litio else {})
    registros: Filas = []
    fuentes = {"A. Archivo": ARCHIVO, "B. Revisado": REVISADO, "C. Sin ajustes": SIN_AJUSTES}
    for variante, filas in fuentes.items():
        celdas.construir(con, anio, filas)
        for producto, condicion in productos.items():
            for mes in range(13):
                filtro = condicion if mes == 0 else f"({condicion}) AND periodo = {mes}"
                grupo = _pareadas(con, filtro)
                if not grupo:
                    continue
                indice: Indice = fisher(grupo)
                efectos = descomponer(grupo)
                registros.append(
                    (anio, producto, variante, mes, indice.fisher, indice.cantidad, *efectos)
                )
    return registros


COLUMNAS_SENSIBILIDAD = {
    "anio": "INTEGER", "producto": "VARCHAR", "variante": "VARCHAR", "mes": "INTEGER",
    "fisher": "DOUBLE", "indice_cantidad": "DOUBLE", "efecto_valor_unitario": "DOUBLE",
    "efecto_cantidad": "DOUBLE",
}  # fmt: skip


def cargar(
    con: duckdb.DuckDBPyConnection, tabla: str, columnas: dict[str, str], filas: Filas
) -> None:
    definicion = ", ".join(f"{nombre} {tipo}" for nombre, tipo in columnas.items())
    con.execute(f"CREATE OR REPLACE TABLE {tabla} ({definicion})")
    con.executemany(f"INSERT INTO {tabla} VALUES ({', '.join('?' * len(columnas))})", filas)
