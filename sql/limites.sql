-- Valor unitario habitual de cada código, unidad y mes, en logaritmos: cuartiles y
-- mediana del grupo más corto que reúne el mínimo de registros (mes, trimestre, año
-- o toda la serie). Con menos registros en toda la serie, el nivel queda nulo.
-- Hay una fila por cada código, unidad y mes con registros evaluables.
WITH filas AS (
    SELECT codigo, unidad_base, anio, (mes + 2) // 3 AS trimestre, mes,
        ln(fob / cantidad_base) AS x
    FROM exportaciones
    WHERE NOT es_servicio AND codigo IS NOT NULL
        AND left(codigo, 2) NOT IN (SELECT capitulo FROM capitulos_grupo_c)
        AND fob > 0 AND cantidad_base > 0
),
por_mes AS (
    SELECT codigo, unidad_base, anio, trimestre, mes, count(*) AS n,
        quantile_cont(x, [0.25, 0.5, 0.75]) AS q
    FROM filas GROUP BY ALL
),
por_trimestre AS (
    SELECT codigo, unidad_base, anio, trimestre, count(*) AS n,
        quantile_cont(x, [0.25, 0.5, 0.75]) AS q
    FROM filas GROUP BY ALL
),
por_anio AS (
    SELECT codigo, unidad_base, anio, count(*) AS n, quantile_cont(x, [0.25, 0.5, 0.75]) AS q
    FROM filas GROUP BY ALL
),
por_serie AS (
    SELECT codigo, unidad_base, count(*) AS n, quantile_cont(x, [0.25, 0.5, 0.75]) AS q
    FROM filas GROUP BY ALL
),
elegidos AS (
    SELECT m.codigo, m.unidad_base, m.anio, m.mes,
        CASE WHEN m.n >= getvariable('min_registros') THEN {'nivel': 'mes', 'n': m.n, 'q': m.q}
             WHEN t.n >= getvariable('min_registros')
                 THEN {'nivel': 'trimestre', 'n': t.n, 'q': t.q}
             WHEN a.n >= getvariable('min_registros') THEN {'nivel': 'año', 'n': a.n, 'q': a.q}
             WHEN s.n >= getvariable('min_registros') THEN {'nivel': 'serie', 'n': s.n, 'q': s.q}
        END AS grupo,
        s.n AS n_serie
    FROM por_mes AS m
    JOIN por_trimestre AS t USING (codigo, unidad_base, anio, trimestre)
    JOIN por_anio AS a USING (codigo, unidad_base, anio)
    JOIN por_serie AS s USING (codigo, unidad_base)
)
SELECT codigo, unidad_base, anio, mes, grupo.nivel AS nivel,
    coalesce(grupo.n, n_serie) AS registros,
    grupo.q[1] AS q1, grupo.q[2] AS mediana, grupo.q[3] AS q3
FROM elegidos
ORDER BY codigo, unidad_base, anio, mes;
