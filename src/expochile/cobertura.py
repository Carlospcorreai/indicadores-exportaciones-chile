"""Cobertura de cada eslabón del IVU, sin calcular índices."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, NamedTuple

import duckdb

from expochile import base, celdas

COLUMNAS = {
    "escenario": "VARCHAR", "eslabon": "INTEGER", "grupo": "VARCHAR", "frecuencia": "VARCHAR",
    "bienes_anterior": "DOUBLE", "bienes_actual": "DOUBLE", "cobertura_anterior": "DOUBLE",
    "cobertura_actual": "DOUBLE", "nuevo_o_discontinuado": "DOUBLE",
    "sin_celda_comparable": "DOUBLE", "grupo_c": "DOUBLE", "familias_excluidas": "DOUBLE",
    "unidades_distintas": "DOUBLE", "valor_grupo_b": "DOUBLE", "valor_atipico": "DOUBLE",
    "atipicos_c": "DOUBLE", "registros_atipicos": "DOUBLE", "cambio_medida": "DOUBLE",
}  # fmt: skip

# Los porcentajes se calculan sobre el valor de bienes de ambos años; grupo B, celdas
# atípicas y cambio de medida, sobre el valor pareado.
CONSULTA = """
WITH base AS (
    SELECT *, CASE WHEN grupo = 'No cobre' THEN 'No cobre' ELSE 'Cobre' END AS parte,
        coalesce(v0, 0) + coalesce(v1, 0) AS v, estado = 'pareada' AS par
    FROM celdas_clasificadas WHERE coalesce(motivo, '') <> 'servicio'
)
SELECT
    getvariable('anio_actual'), coalesce(parte, 'Total'),
    CASE WHEN parte = 'Cobre' THEN getvariable('frecuencia_general')
         WHEN parte = 'No cobre' THEN getvariable('frecuencia')
         WHEN getvariable('frecuencia') = getvariable('frecuencia_general')
             THEN getvariable('frecuencia_general')
         ELSE 'mixta' END,
    sum(v0), sum(v1),
    sum(v0) FILTER (par) / sum(v0), sum(v1) FILTER (par) / sum(v1),
    coalesce(sum(v) FILTER (estado = 'nuevo o discontinuado'), 0) / sum(v),
    coalesce(sum(v) FILTER (estado = 'sin celda comparable'), 0) / sum(v),
    coalesce(sum(v) FILTER (motivo = 'grupo C'), 0) / sum(v),
    coalesce(sum(v) FILTER (starts_with(motivo, 'familia')), 0) / sum(v),
    coalesce(sum(v) FILTER (motivo = 'unidades distintas'), 0) / sum(v),
    coalesce(sum(v) FILTER (par AND homogeneidad = 'B'), 0) / sum(v) FILTER (par),
    coalesce(sum(v) FILTER (atipico), 0) / sum(v) FILTER (par),
    $1,
    coalesce(sum(v) FILTER (estado = 'registro atípico'), 0) / sum(v),
    coalesce(sum(v) FILTER (par AND cambia_medida), 0) / sum(v) FILTER (par)
FROM base GROUP BY ROLLUP (parte) ORDER BY 2
"""


VIGENTE = "regla vigente"
ALTERNATIVA = "prueba en todas las familias"


def medir(
    con: duckdb.DuckDBPyConnection, parametros: dict[str, Any], eslabon: int
) -> list[tuple[Any, ...]]:
    """Cobertura con la regla vigente; deja construidas las celdas del eslabón.

    En los cambios de arancel agrega una alternativa más estricta, que exige el
    grupo A también a las familias que solo dividen o solo unen códigos.
    """

    def filas(escenario: str) -> list[tuple[Any, ...]]:
        celdas.construir(con, eslabon, "SELECT * FROM exportaciones")
        c = celdas.ajustar_c(con, parametros)
        return [(escenario, *fila) for fila in con.execute(CONSULTA, [c]).fetchall()]

    alternativa = []
    if con.execute("SELECT count(*) FROM familias WHERE eslabon = $1", [eslabon]).fetchall()[0][0]:
        celdas.fijar_familias_con_prueba(con, ["1 a n", "n a 1", "n a n"])
        alternativa = filas(ALTERNATIVA)
        criterios = parametros["ivu"]["criterios"]
        celdas.fijar_familias_con_prueba(con, criterios["familias_con_prueba"])
    return filas(VIGENTE) + alternativa


COLUMNAS_FAMILIAS = {
    "eslabon": "INTEGER", "familia": "VARCHAR", "tipo": "VARCHAR", "codigos_antiguos": "VARCHAR",
    "codigos_nuevos": "VARCHAR", "fob_anterior": "DOUBLE", "fob_actual": "DOUBLE",
    "tratamiento": "VARCHAR",
}  # fmt: skip


class Trabajo(NamedTuple):
    parametros: dict[str, Any]
    capitulos_c: list[str]
    salidas: Path
    referencias: Path
    limites: Path
    eslabon: int


def medir_eslabon(trabajo: Trabajo) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    """Cobertura y familias de un eslabón. Se ejecuta en un proceso propio."""
    parametros, eslabon = trabajo.parametros, trabajo.eslabon
    rutas = [trabajo.salidas / f"{anio}.parquet" for anio in (eslabon - 1, eslabon)]
    with base.conectar(
        parametros, rutas, trabajo.referencias, base.UN_HILO, trabajo.limites
    ) as con:
        celdas.preparar(con, parametros, trabajo.capitulos_c)
        return medir(con, parametros, eslabon), medir_familias(con)


def medir_todos(trabajos: list[Trabajo]) -> Any:
    with ProcessPoolExecutor(max_workers=base.PROCESOS) as grupo:
        return list(grupo.map(medir_eslabon, trabajos))


def medir_familias(con: duckdb.DuckDBPyConnection) -> list[tuple[Any, ...]]:
    """Valor y tratamiento de cada familia del último eslabón construido."""
    return con.execute(
        """
        WITH codigos AS (
            SELECT familia, any_value(tipo) AS tipo,
                string_agg(codigo, ' ' ORDER BY codigo)
                    FILTER (anio = getvariable('anio_actual') - 1) AS antiguos,
                string_agg(codigo, ' ' ORDER BY codigo)
                    FILTER (anio = getvariable('anio_actual')) AS nuevos
            FROM familias WHERE eslabon = getvariable('anio_actual') GROUP BY familia
        ),
        valores AS (
            SELECT codigo AS familia, coalesce(sum(v0), 0) AS v0, coalesce(sum(v1), 0) AS v1
            FROM celdas_clasificadas WHERE coalesce(motivo, '') <> 'servicio' GROUP BY codigo
        )
        SELECT getvariable('anio_actual'), c.familia, c.tipo, c.antiguos, c.nuevos, v.v0, v.v1,
            coalesce(x.motivo, CASE
                WHEN left(c.familia, 2) IN (SELECT capitulo FROM capitulos_grupo_c) THEN 'grupo C'
                ELSE 'comparable' END)
        FROM codigos AS c JOIN valores AS v USING (familia)
        LEFT JOIN familias_excluidas AS x USING (familia)
        ORDER BY v.v0 + v.v1 DESC, c.familia
        """
    ).fetchall()
