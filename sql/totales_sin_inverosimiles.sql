-- Total anual por grupo, con y sin los registros marcados como inverosímiles.
WITH medianas AS (
    SELECT anio, codigo, unidad, median(fob / cantidad) AS mediana
    FROM exportaciones
    WHERE fob > 0 AND cantidad > 0
    GROUP BY anio, codigo, unidad
),
filas AS (
    SELECT e.anio, unnest([e.grupo, 'Total']) AS grupo, e.fob,
        coalesce(
            e.cantidad > 0
            AND e.fob >= getvariable('fob_minimo')
            AND e.fob / e.cantidad >= getvariable('veces_mediana') * m.mediana
            AND e.fob >= getvariable('veces_original') * e.fob_original,
            false
        ) AS marcado
    FROM exportaciones AS e
    LEFT JOIN medianas AS m
        ON m.anio = e.anio AND m.codigo = e.codigo AND m.unidad IS NOT DISTINCT FROM e.unidad
)
SELECT
    anio, grupo,
    sum(fob) AS fob_usd,
    count(*) FILTER (marcado) AS registros_marcados,
    coalesce(sum(fob) FILTER (marcado), 0) AS fob_marcado_usd,
    sum(fob) FILTER (NOT marcado) AS fob_sin_marcados_usd
FROM filas
GROUP BY anio, grupo
ORDER BY anio, grupo;
