"""Contraste con las tablas oficiales de Aduanas. No modifica los datos."""

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import duckdb

# Todas las combinaciones de código y mes, estén en el archivo, en la tabla o en ambos.
COMPARACION = """
CREATE OR REPLACE TABLE comparacion AS
WITH archivo AS (
    SELECT anio, mes, codigo, medida, sum(valor) AS valor
    FROM (
        UNPIVOT (SELECT anio, mes, codigo, fob AS monto, peso_bruto AS peso FROM exportaciones)
        ON monto, peso INTO NAME medida VALUE valor
    )
    GROUP BY ALL
),
oficial AS (
    SELECT anio, mes, concepto AS codigo, medida, sum(valor) AS valor
    FROM oficial_codigo
    WHERE frecuencia = 'mensual' AND anio IN (SELECT DISTINCT anio FROM salidas)
    GROUP BY ALL
)
-- Las tablas mensuales empiezan en 2014: antes no hay con qué comparar.
SELECT
    anio, mes, codigo, medida,
    coalesce(a.valor, 0) AS archivo,
    coalesce(o.valor, 0) AS oficial,
    -- Al centavo: el orden de la suma cambia los últimos decimales.
    round(coalesce(a.valor, 0) - coalesce(o.valor, 0), 2) AS diferencia
FROM archivo AS a
FULL JOIN oficial AS o USING (anio, mes, codigo, medida)
WHERE anio IN (SELECT anio FROM oficial)
"""


def comparar(con: duckdb.DuckDBPyConnection, tolerancia: float) -> list[tuple[Any, ...]]:
    """Resumen por año y medida de la comparación por código y mes."""
    con.execute(COMPARACION)
    return con.execute(
        """
        SELECT anio, medida, count(*) FILTER (archivo <> 0 OR oficial <> 0),
            count(*) FILTER (abs(diferencia) > $1),
            sum(archivo), sum(oficial), sum(abs(diferencia)) FILTER (abs(diferencia) > $1)
        FROM comparacion GROUP BY anio, medida ORDER BY anio, medida
        """,
        [tolerancia],
    ).fetchall()


def documentar(
    con: duckdb.DuckDBPyConnection, tolerancia: float, destino: Path, comando: str
) -> None:
    """Escribe el contraste en Markdown."""
    resumen = comparar(con, tolerancia)
    anual = con.execute(
        """
        WITH a AS (SELECT anio, sum(fob) AS v FROM exportaciones GROUP BY anio)
        SELECT anio, a.v, o.valor FROM a
        JOIN oficial_codigo_total AS o USING (anio)
        WHERE o.frecuencia = 'anual' AND o.medida = 'monto' ORDER BY anio
        """
    ).fetchall()
    productos = con.execute(
        """
        WITH a AS (
            SELECT anio, categoria, sum(fob) AS v FROM exportaciones GROUP BY anio, categoria
        ), o AS (
            SELECT anio, trim(concepto) AS categoria, sum(valor) AS v FROM oficial_producto
            WHERE frecuencia = 'mensual' AND medida = 'monto' GROUP BY ALL
        )
        SELECT anio, categoria, a.v, o.v FROM a JOIN o USING (anio, categoria)
        WHERE categoria IN ('Cobre', 'Minerales de cobre y sus concentrados', 'Litio')
        ORDER BY anio, categoria
        """
    ).fetchall()
    codigos = con.execute(
        """
        SELECT anio, codigo, count(*), sum(diferencia), sum(abs(diferencia))
        FROM comparacion WHERE medida = 'monto' AND abs(diferencia) > $1
        GROUP BY anio, codigo
        QUALIFY row_number() OVER (PARTITION BY anio ORDER BY sum(abs(diferencia)) DESC) <= 5
        ORDER BY anio, 5 DESC
        """,
        [tolerancia],
    ).fetchall()
    revision = con.execute(
        """
        WITH a AS (SELECT anio, codigo, sum(fob) AS v FROM exportaciones GROUP BY ALL),
        o AS (
            SELECT anio, concepto AS codigo, sum(valor) AS v FROM oficial_codigo
            WHERE frecuencia = 'anual' AND medida = 'monto'
                AND anio IN (SELECT DISTINCT anio FROM salidas) GROUP BY ALL
        )
        SELECT anio, codigo, coalesce(a.v, 0), coalesce(o.v, 0),
            round(coalesce(a.v, 0) - coalesce(o.v, 0), 2) AS d
        FROM a FULL JOIN o USING (anio, codigo)
        WHERE abs(d) > $1
        QUALIFY row_number() OVER (PARTITION BY anio ORDER BY abs(d) DESC, codigo) <= 5
        ORDER BY anio, abs(d) DESC
        """,
        [tolerancia],
    ).fetchall()
    partes = [
        "# Validación contra las tablas oficiales de Aduanas\n",
        f"Generado por `make {comando}`. Los datos no se ajustan para que coincidan. "
        "Montos en US$ MM y pesos en miles de toneladas.\n",
        "## Por código y mes, contra la tabla mensual\n",
        f"Una combinación difiere si la distancia supera US$ {tolerancia:g} o "
        f"{tolerancia:g} kilo.\n",
        _tabla(
            ["Año", "Medida", "Combinaciones", "Difieren", "Archivo", "Tabla", "Suma absoluta"],
            ([a, m, _n(n, 0), _n(d, 0), _mm(x), _mm(y), _mm(z or 0)]
             for a, m, n, d, x, y, z in resumen),
        ),
        "Códigos con más diferencias en monto:\n",
        _tabla(
            ["Año", "Código", "Meses que difieren", "Diferencia neta", "Suma absoluta"],
            ([a, c or "Sin código", n, _mm(d), _mm(x)] for a, c, n, d, x in codigos),
        ),
        "## Cobre y litio, contra la tabla mensual por producto\n",
        _tabla(
            ["Año", "Categoría", "Archivo", "Tabla", "Diferencia"],
            ([a, c, _mm(x), _mm(y), _pct(x / y - 1)] for a, c, x, y in productos),
        ),
        "## Total anual, contra la tabla anual revisada\n",
        "La tabla anual incluye revisiones posteriores que el archivo no trae.\n",
        _tabla(
            ["Año", "Archivo", "Tabla", "Diferencia"],
            ([a, _mm(x), _mm(y), _pct(x / y - 1)] for a, x, y in anual),
        ),
        "Códigos con mayor diferencia contra la tabla anual:\n",
        _tabla(
            ["Año", "Código", "Archivo", "Tabla", "Diferencia"],
            ([a, c or "Sin código", _mm(x), _mm(y), _mm(d)] for a, c, x, y, d in revision),
        ),
    ]
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(partes).rstrip() + "\n", encoding="utf-8")


def _n(valor: float, decimales: int) -> str:
    """Número con punto de miles y coma decimal."""
    texto = f"{valor:,.{decimales}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return "0" + texto[2:] if texto.strip("-0,") == "" and texto.startswith("-") else texto


def _mm(valor: float) -> str:
    return _n(valor / 1e6, 1)


def _pct(valor: float) -> str:
    return _n(100 * valor, 2) + "%"


def _tabla(encabezado: list[str], filas: Iterable[list[Any]]) -> str:
    lineas = ["| " + " | ".join(encabezado) + " |", "|" + "---|" * len(encabezado)]
    lineas += ["| " + " | ".join(str(v) for v in fila) + " |" for fila in filas]
    return "\n".join(lineas) + "\n"
