"""Registros atípicos: valor unitario habitual de cada producto, resumen y variantes.

La regla está en METODOLOGIA_IVU.md, sección 7, y sus parámetros en la sección
registros_atipicos de config/parametros.toml. La marca de cada registro se calcula en
la vista exportaciones (sql/exportaciones.sql).
"""

import os
from pathlib import Path
from typing import Any

import duckdb

from expochile.base import guardar, leer_sql
from expochile.validacion import _mm, _n, _pct, _tabla

# Con este valor, ninguna celda cambia de medida (sección 7.2).
SIN_LIMITE = 1e300
NORMAL = "dentro de los límites"
TABLAS = ["registros_atipicos", "atipicos_codigos", "atipicos_deteccion"]
CODIGOS = 25

# Consultas de filas de las variantes. Las celdas las arma sql/celdas.sql.
TODOS = "SELECT * REPLACE (CAST(NULL AS VARCHAR) AS atipico) FROM exportaciones"
# Práctica de Naciones Unidas y del ITC: el registro atípico se conserva y su cantidad se
# estima con el valor unitario mediano de su producto.
ESTIMADA = """
SELECT * REPLACE (
    CASE WHEN atipico IS NULL THEN cantidad ELSE fob / exp(ref_mediana) END AS cantidad,
    CASE WHEN atipico IS NULL THEN unidad ELSE unidad_base END AS unidad,
    CAST(NULL AS VARCHAR) AS atipico
)
FROM exportaciones
"""


def con_limites(veces_rango: float, factor_min: float, factor_max: float) -> str:
    """Filas con otros límites para el valor unitario. Las otras dos condiciones siguen igual."""
    return f"""
    SELECT * REPLACE (
        CASE
            WHEN atipico IN ('neto mayor que el bruto', 'ajuste de valor') THEN atipico
            WHEN fuera_de_limites(
                ln_valor_unitario, ref_q1, ref_mediana, ref_q3,
                {veces_rango!r}, {factor_min!r}, {factor_max!r}
            ) THEN 'valor unitario'
        END AS atipico
    )
    FROM exportaciones
    """


def desactivar(parametros: dict[str, Any]) -> dict[str, Any]:
    """Parámetros sin la corrección de medida. Los usa el piloto, anterior a esta regla."""
    return parametros | {
        "registros_atipicos": parametros["registros_atipicos"] | {"cambio_medida": SIN_LIMITE}
    }


def calcular_limites(con: duckdb.DuckDBPyConnection, destino: Path) -> int:
    """Escribe el valor unitario habitual por código, unidad y mes.

    Necesita todos los años de la serie y la tabla capitulos_grupo_c (celdas.preparar).
    """
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_suffix(".parcial")
    con.execute(f"CREATE OR REPLACE TEMP TABLE nuevos_limites AS {leer_sql('limites')}")
    con.table("nuevos_limites").write_parquet(str(parcial))
    os.replace(parcial, destino)
    return int(con.execute("SELECT count(*) FROM nuevos_limites").fetchall()[0][0])


def resumir(con: duckdb.DuckDBPyConnection, carpeta: Path, documento: Path) -> dict[str, int]:
    """Guarda las tres tablas de la regla y escribe docs/atipicos.md."""
    filas = {nombre: guardar(con, leer_sql(nombre), carpeta, nombre) for nombre in TABLAS}
    for nombre in TABLAS:
        con.read_parquet(str(carpeta / f"{nombre}.parquet")).create_view(f"r_{nombre}", replace=True)
    documento.write_text(_texto(con), encoding="utf-8")
    return filas


def _texto(con: duckdb.DuckDBPyConnection) -> str:
    grupo = "CASE WHEN grupo = 'No cobre' THEN grupo ELSE 'Cobre' END"
    marcado = "resultado NOT IN ('dentro de los límites', 'menos registros que el mínimo', 'no evaluable')"
    resultados = con.execute(
        f"""
        SELECT resultado, sum(registros), sum(fob_usd),
            coalesce(sum(fob_usd) FILTER (grupo <> 'No cobre'), 0),
            coalesce(sum(fob_usd) FILTER (grupo = 'No cobre'), 0)
        FROM r_registros_atipicos GROUP BY resultado ORDER BY {marcado}, 3 DESC
        """
    ).fetchall()
    anual = con.execute(
        f"""
        SELECT anio, coalesce(sum(registros) FILTER ({marcado}), 0),
            coalesce(sum(fob_usd) FILTER ({marcado} AND {grupo} = 'Cobre'), 0) AS cobre,
            coalesce(cobre / sum(fob_usd) FILTER ({grupo} = 'Cobre'), 0),
            coalesce(sum(fob_usd) FILTER ({marcado} AND {grupo} = 'No cobre'), 0) AS no_cobre,
            coalesce(no_cobre / sum(fob_usd) FILTER ({grupo} = 'No cobre'), 0)
        FROM r_registros_atipicos GROUP BY anio ORDER BY anio
        """
    ).fetchall()
    evidencia = con.execute(
        f"""
        SELECT resultado, lado, dato_alternativo, sum(registros), sum(fob_usd)
        FROM r_registros_atipicos WHERE {marcado} GROUP BY ALL ORDER BY 1, 5 DESC
        """
    ).fetchall()
    deteccion = con.execute("FROM r_atipicos_deteccion ORDER BY factor, grupo").fetchall()
    codigos = con.execute(
        f"""
        SELECT codigo, categoria, registros_atipicos, fob_atipico_usd, fob_atipico_usd / fob_usd
        FROM r_atipicos_codigos ORDER BY fob_atipico_usd DESC, codigo LIMIT {CODIGOS}
        """
    ).fetchall()
    return "\n".join([
        "# Registros atípicos, 2012–2026\n",
        "Generado por `make serie`. La regla está en "
        "[`METODOLOGIA_IVU.md`](../METODOLOGIA_IVU.md), sección 7. Montos en US$ MM corrientes. "
        "Los registros atípicos no entran al valor unitario ni a la cantidad; su monto sigue en "
        "los totales exportados.\n",
        "## Resultado de la regla\n",
        "No evaluable: servicios, maquinaria, vehículos y otros productos del grupo C, y "
        "registros sin código, sin cantidad o con monto no positivo.\n",
        _tabla(["Resultado", "Registros", "FOB", "Cobre", "No cobre"],
               ([r, _n(n, 0), *map(_mm, montos)] for r, n, *montos in resultados)),
        "## Monto atípico por año\n",
        _tabla(["Año", "Registros", "Cobre", "% del cobre", "No cobre", "% de no cobre"],
               ([a, _n(n, 0), _mm(c), _pct(pc), _mm(nc), _pct(pnc)]
                for a, n, c, pc, nc, pnc in anual)),
        "## Señales adicionales\n",
        "El dato alternativo es el que devuelve el registro a los límites de su producto: el "
        "valor FOB original en vez del ajustado, o el peso bruto en vez de la cantidad. "
        "\"Ninguno\" significa que solo hay una distancia estadística.\n",
        _tabla(["Condición", "Lado", "Dato alternativo", "Registros", "FOB"],
               ([m, lado, d, _n(n, 0), _mm(v)] for m, lado, d, n, v in evidencia)),
        "## Poder de detección\n",
        "Parte del valor y de los registros normales que quedaría fuera de los límites si su "
        "cantidad se multiplicara o dividiera por cada factor. Cuenta solo la condición del "
        "valor unitario.\n",
        _tabla(["Factor", "Grupo", "Valor, si se multiplica", "Valor, si se divide",
                "Registros, si se multiplica", "Registros, si se divide"],
               ([_n(f, 0), g, *map(_pct, partes)] for g, f, *partes in deteccion)),
        f"## Los {CODIGOS} códigos con más monto atípico\n",
        _tabla(["Código", "Categoría", "Registros", "FOB atípico", "% del código"],
               ([c, k, _n(n, 0), _mm(v), _pct(p)] for c, k, n, v, p in codigos)),
    ]).rstrip() + "\n"  # fmt: skip
