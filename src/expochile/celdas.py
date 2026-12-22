"""Construye las celdas del IVU y aplica los criterios de config/parametros.toml."""

from typing import Any

import duckdb

from expochile.base import leer_sql


class ErrorCriterio(RuntimeError):
    """Los datos no cumplen un criterio fijado en el piloto."""


def preparar(
    con: duckdb.DuckDBPyConnection, parametros: dict[str, Any], capitulos_c: list[str]
) -> None:
    """Carga los criterios como tablas y variables de DuckDB."""
    ivu = parametros["ivu"]
    criterios = ivu["criterios"]
    con.execute("CREATE OR REPLACE TABLE capitulos_grupo_c (capitulo VARCHAR)")
    con.executemany("INSERT INTO capitulos_grupo_c VALUES (?)", [(c,) for c in capitulos_c])
    con.execute("CREATE OR REPLACE TABLE codigos_sin_pais (codigo VARCHAR)")
    if not ivu["catodos_separar_por_pais"]:
        codigos = [(c,) for c in ivu["codigos_catodos"]]
        con.executemany("INSERT INTO codigos_sin_pais VALUES (?)", codigos)
    con.execute(
        "CREATE OR REPLACE TABLE conversiones (unidad VARCHAR, unidad_base VARCHAR, factor DOUBLE)"
    )
    conversiones = [(u, base, factor) for u, (base, factor) in ivu["conversiones"].items()]
    if conversiones:
        con.executemany("INSERT INTO conversiones VALUES (?, ?, ?)", conversiones)
    variables = {
        "frecuencia": criterios["frecuencia_celda"],
        "cv_max": criterios["coeficiente_variacion_max"],
        "valor_homogeneo": criterios["valor_homogeneo_min"],
        "atipicos_c": criterios["atipicos_c"],
        "distancia_minima": criterios["atipicos_distancia_minima"],
        "min_celdas": criterios["atipicos_min_celdas"],
    }
    for nombre, valor in variables.items():
        fijar(con, nombre, valor)


def fijar(con: duckdb.DuckDBPyConnection, nombre: str, valor: str | float) -> None:
    literal = "'" + valor.replace("'", "''") + "'" if isinstance(valor, str) else repr(valor)
    con.execute(f"SET VARIABLE {nombre} = {literal}")


def construir(con: duckdb.DuckDBPyConnection, anio_actual: int, filas: str) -> None:
    """Crea celdas y celdas_clasificadas a partir de una consulta de filas.

    La consulta debe entregar las columnas de exportaciones con el FOB y la
    cantidad de la variante que se quiere calcular.
    """
    con.execute(f"CREATE OR REPLACE TABLE filas_ivu AS {filas}")
    fijar(con, "anio_actual", anio_actual)
    con.execute(leer_sql("celdas"))
    con.execute(leer_sql("clasificar_celdas"))
    repetidas = con.execute(
        "SELECT (SELECT count(*) FROM celdas) - (SELECT count(*) FROM celdas_clasificadas)"
    ).fetchall()[0][0]
    if repetidas:
        raise AssertionError("la clasificación cambió la cantidad de celdas")


def revisar_criterios(con: duckdb.DuckDBPyConnection, parametros: dict[str, Any]) -> None:
    """Comprueba la cobertura de no cobre y el valor marcado como atípico."""
    criterios = parametros["ivu"]["criterios"]
    cobertura, atipicos = con.execute(
        """
        SELECT
            least(
                sum(v0) FILTER (estado = 'pareada' AND grupo = 'No cobre')
                    / sum(v0) FILTER (coalesce(motivo, '') <> 'servicio' AND grupo = 'No cobre'),
                sum(v1) FILTER (estado = 'pareada' AND grupo = 'No cobre')
                    / sum(v1) FILTER (coalesce(motivo, '') <> 'servicio' AND grupo = 'No cobre')
            ),
            sum(v0 + v1) FILTER (atipico) / sum(v0 + v1) FILTER (estado = 'pareada')
        FROM celdas_clasificadas
        """
    ).fetchall()[0]
    print(f"cobertura no cobre: {cobertura:.1%}; valor atípico: {atipicos or 0:.1%}")
    if cobertura < criterios["cobertura_minima"]:
        raise ErrorCriterio(f"cobertura no cobre de {cobertura:.1%}: corresponde usar trimestre")
    if (atipicos or 0) > criterios["atipicos_valor_max"]:
        raise ErrorCriterio(f"atípicos por {atipicos:.1%} del valor: corresponde subir C")
