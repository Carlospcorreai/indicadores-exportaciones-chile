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
    if capitulos_c:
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
    con.execute("CREATE OR REPLACE TABLE eslabones_trimestrales (anio INTEGER)")
    trimestrales = [(anio,) for anio in criterios["eslabones_trimestrales"]]
    if trimestrales:
        con.executemany("INSERT INTO eslabones_trimestrales VALUES (?)", trimestrales)
    fijar_familias_con_prueba(con, criterios["familias_con_prueba"])
    variables = {
        "frecuencia_general": criterios["frecuencia_celda"],
        "cv_max": criterios["coeficiente_variacion_max"],
        "valor_homogeneo": criterios["valor_homogeneo_min"],
        "atipicos_c": criterios["atipicos_c"],
        "distancia_minima": criterios["atipicos_distancia_minima"],
        "min_celdas": criterios["atipicos_min_celdas"],
    }
    for nombre, valor in variables.items():
        fijar(con, nombre, valor)


def fijar_familias_con_prueba(con: duckdb.DuckDBPyConnection, tipos: list[str]) -> None:
    con.execute("CREATE OR REPLACE TABLE familias_con_prueba (tipo VARCHAR)")
    if tipos:
        con.executemany("INSERT INTO familias_con_prueba VALUES (?)", [(t,) for t in tipos])


def fijar(con: duckdb.DuckDBPyConnection, nombre: str, valor: str | float) -> None:
    literal = "'" + valor.replace("'", "''") + "'" if isinstance(valor, str) else repr(valor)
    con.execute(f"SET VARIABLE {nombre} = {literal}")


def construir(
    con: duckdb.DuckDBPyConnection,
    anio_actual: int,
    filas: str,
    *,
    anio_anterior: int | None = None,
    frecuencia: str | None = None,
    seis_digitos: bool = False,
) -> None:
    """Crea celdas y celdas_clasificadas a partir de una consulta de filas.

    La consulta debe entregar las columnas de exportaciones con el FOB y la
    cantidad de la variante que se quiere calcular. La frecuencia puede ser mes,
    trimestre (solo no cobre) o anio; si falta, se aplica la regla del eslabón.
    """
    fijar(con, "anio_actual", anio_actual)
    fijar(con, "anio_anterior", anio_actual - 1 if anio_anterior is None else anio_anterior)
    if frecuencia is None:
        trimestral = con.execute(
            "SELECT count(*) FROM eslabones_trimestrales WHERE anio = $1", [anio_actual]
        ).fetchall()[0][0]
        general = con.execute("SELECT getvariable('frecuencia_general')").fetchall()[0][0]
        frecuencia = "trimestre" if trimestral else general
    fijar(con, "frecuencia", frecuencia)
    con.execute(f"CREATE OR REPLACE TEMP VIEW origen_ivu AS {filas}")
    con.execute(leer_sql("eslabon"))
    if seis_digitos:
        con.execute(leer_sql("seis_digitos"))
    con.execute(leer_sql("celdas"))
    con.execute(leer_sql("clasificar_celdas"))
    con.execute(leer_sql("familias_excluidas"))
    if con.execute("SELECT count(*) FROM familias_excluidas").fetchall()[0][0]:
        con.execute(
            """
            UPDATE celdas SET motivo = f.motivo, estado = 'no descomponible'
            FROM familias_excluidas AS f WHERE f.familia = celdas.codigo AND celdas.motivo IS NULL
            """
        )
        con.execute(leer_sql("clasificar_celdas"))
    repetidas = con.execute(
        "SELECT (SELECT count(*) FROM celdas) - (SELECT count(*) FROM celdas_clasificadas)"
    ).fetchall()[0][0]
    if repetidas:
        raise AssertionError("la clasificación cambió la cantidad de celdas")


def ajustar_c(con: duckdb.DuckDBPyConnection, parametros: dict[str, Any]) -> float:
    """Sube C de uno en uno hasta que los atípicos no pasen del valor máximo."""
    criterios = parametros["ivu"]["criterios"]
    c = criterios["atipicos_c"]
    consulta = """
        SELECT coalesce(sum(v0 + v1) FILTER (multiplo > $1) / sum(v0 + v1), 0)
        FROM celdas_clasificadas WHERE estado = 'pareada'
    """
    while con.execute(consulta, [c]).fetchall()[0][0] > criterios["atipicos_valor_max"]:
        c += 1
    con.execute("UPDATE celdas_clasificadas SET atipico = coalesce(multiplo > $1, false)", [c])
    return c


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
