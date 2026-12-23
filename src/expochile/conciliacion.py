"""Explica por código la diferencia anual entre los archivos y Aduanas."""

from pathlib import Path

import duckdb

from expochile.validacion import _mm, _n, _pct, _tabla

# Una fila por año y código, con la causa verosímil de su diferencia.
DIFERENCIAS = """
CREATE OR REPLACE TABLE conciliacion AS
WITH archivo AS (
    SELECT anio, coalesce(codigo, '') AS codigo, any_value(categoria) AS categoria,
        any_value(grupo) AS grupo, sum(fob) AS fob, sum(peso_bruto) AS peso,
        coalesce(sum(fob) FILTER (modalidad_venta IN ('2', '3', '4')), 0) AS por_definir
    FROM exportaciones GROUP BY anio, coalesce(codigo, '')
),
oficial AS (
    SELECT anio, coalesce(concepto, '') AS codigo,
        sum(valor) FILTER (medida = 'monto') AS fob, sum(valor) FILTER (medida = 'peso') AS peso
    FROM oficial_codigo
    WHERE frecuencia = 'anual' AND anio IN (SELECT DISTINCT anio FROM salidas)
    GROUP BY ALL
),
unidas AS (
    SELECT anio, codigo, a.categoria, a.grupo,
        coalesce(a.fob, 0) AS archivo, coalesce(o.fob, 0) AS oficial,
        round(coalesce(a.fob, 0) - coalesce(o.fob, 0), 2) AS diferencia,
        coalesce(a.peso, 0) AS peso_archivo, coalesce(o.peso, 0) AS peso_oficial,
        a.por_definir / nullif(a.fob, 0) AS parte_por_definir
    FROM archivo AS a FULL JOIN oficial AS o USING (anio, codigo)
    WHERE anio IN (SELECT anio FROM oficial)
)
SELECT *,
    CASE
        WHEN left(codigo, 2) IN ('00', '99') OR codigo = '' THEN 'Código especial o vacío'
        WHEN abs(peso_archivo - peso_oficial) > 0.01 * greatest(peso_archivo, peso_oficial)
            THEN 'Cambia también el peso'
        WHEN parte_por_definir >= 0.5 THEN 'Mismo peso, precio por definir'
        ELSE 'Mismo peso, otra modalidad'
    END AS causa
FROM unidas
"""
CAUSAS = [
    "Mismo peso, precio por definir",
    "Mismo peso, otra modalidad",
    "Cambia también el peso",
    "Código especial o vacío",
]
PRINCIPALES = 6


def documentar(con: duckdb.DuckDBPyConnection, tolerancia: float, destino: Path) -> None:
    con.execute(DIFERENCIAS)
    anual = con.execute(
        "SELECT anio, sum(archivo), sum(oficial), sum(diferencia), sum(abs(diferencia)), "
        "sum(diferencia) FILTER (grupo <> 'No cobre') FROM conciliacion GROUP BY anio ORDER BY anio"
    ).fetchall()
    causas = {
        (anio, causa): valor
        for anio, causa, valor in con.execute(
            "SELECT anio, causa, sum(diferencia) FROM conciliacion GROUP BY ALL"
        ).fetchall()
    }
    concentracion = con.execute(
        """
        WITH orden AS (
            SELECT anio, abs(diferencia) AS d,
                sum(abs(diferencia)) OVER (PARTITION BY anio ORDER BY abs(diferencia) DESC, codigo)
                    AS acumulado,
                sum(abs(diferencia)) OVER (PARTITION BY anio) AS total
            FROM conciliacion WHERE abs(diferencia) > $1
        )
        SELECT anio, count(*), count(*) FILTER (acumulado - d < 0.8 * total)
        FROM orden GROUP BY anio ORDER BY anio
        """,
        [tolerancia],
    ).fetchall()
    codigos = con.execute(
        f"""
        SELECT anio, codigo, categoria, archivo, oficial, diferencia, causa FROM conciliacion
        WHERE abs(diferencia) > 1e6
        QUALIFY row_number() OVER (PARTITION BY anio ORDER BY abs(diferencia) DESC, codigo)
            <= {PRINCIPALES}
        ORDER BY anio, abs(diferencia) DESC
        """
    ).fetchall()
    meses = con.execute(
        """
        SELECT anio, sum(diferencia) FILTER (mes <= 6), sum(diferencia) FILTER (mes > 6),
            arg_max(mes, abs(d)), arg_max(d, abs(d))
        FROM (
            SELECT anio, mes, sum(diferencia) AS diferencia, sum(diferencia) AS d
            FROM comparacion WHERE medida = 'monto' GROUP BY anio, mes
        )
        GROUP BY anio HAVING sum(abs(d)) > 1e6 ORDER BY anio
        """
    ).fetchall()
    partes = [
        "# Conciliación con las tablas anuales de Aduanas\n",
        "Generado por `make serie`. Diferencia = archivo menos tabla, en US$ MM. "
        "Los datos no se corrigen. La tabla anual de 2026 todavía no existe.\n",
        "## Resumen\n",
        _tabla(
            ["Año", "Archivo", "Tabla", "Diferencia", "%", "Suma absoluta", "Cobre"],
            ([a, _mm(x), _mm(y), _mm(d), _pct(d / y), _mm(z), _mm(c or 0)]
             for a, x, y, d, z, c in anual),
        ),
        "## Causas verosímiles\n",
        "Cada código se clasifica una vez por año. Con el mismo peso (hasta 1% de diferencia) "
        "y al menos la mitad del valor en modalidades 2, 3 o 4, la diferencia es coherente con "
        "ajustes tardíos de precio. La clasificación es una inferencia: Aduanas no publica el "
        "motivo de cada revisión.\n",
        _tabla(
            ["Año", *CAUSAS],
            ([a, *(_mm(causas.get((a, c), 0)) for c in CAUSAS)] for a, *_ in anual),
        ),
        "## Concentración\n",
        f"Códigos con diferencia mayor que US$ {tolerancia:g} y cuántos bastan para reunir 80% de "
        "la suma absoluta.\n",
        _tabla(["Año", "Difieren", "Reúnen 80%"], ([a, _n(n, 0), k] for a, n, k in concentracion)),
        "## Códigos principales\n",
        f"Hasta {PRINCIPALES} por año, con más de US$ 1 MM de diferencia.\n",
        _tabla(
            ["Año", "Código", "Categoría", "Archivo", "Tabla", "Diferencia", "Causa verosímil"],
            ([a, c or "Sin código", k or "Solo en la tabla", _mm(x), _mm(y), _mm(d), z]
             for a, c, k, x, y, d, z in codigos),
        ),
        "## Distribución en el año\n",
        "Diferencia contra la tabla mensual, por semestre. La tabla mensual incluye revisiones en "
        "2018–2021; en 2022–2026 coincide con el archivo salvo códigos especiales.\n",
        _tabla(
            ["Año", "Enero a junio", "Julio a diciembre", "Mes con más diferencia", "Diferencia"],
            ([a, _mm(x or 0), _mm(y or 0), m, _mm(d)] for a, x, y, m, d in meses),
        ),
    ]  # fmt: skip
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(partes).rstrip() + "\n", encoding="utf-8")
