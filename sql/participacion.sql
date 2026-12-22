-- Ranking y participación en el FOB anual por dimensión.
WITH largo AS (
    UNPIVOT (
        SELECT
            anio,
            fob,
            coalesce(left(codigo, 2), 'Sin información') AS capitulo,
            coalesce(left(codigo, 4), 'Sin información') AS partida,
            coalesce(codigo, 'Sin información') AS producto,
            categoria,
            coalesce(pais, 'Sin información') AS pais,
            coalesce(region, 'Sin información') AS region,
            coalesce(aduana, 'Sin información') AS aduana,
            coalesce(via_transporte, 'Sin información') AS via_transporte
        FROM exportaciones
    )
    ON capitulo, partida, producto, categoria, pais, region, aduana, via_transporte
    INTO NAME dimension VALUE clave
),
sumas AS (
    SELECT anio, dimension, clave, sum(fob) AS fob_usd
    FROM largo
    GROUP BY anio, dimension, clave
)
SELECT
    s.anio,
    s.dimension,
    row_number() OVER (PARTITION BY s.anio, s.dimension ORDER BY s.fob_usd DESC, s.clave) AS lugar,
    s.clave,
    coalesce(p.nombre, r.nombre, a.nombre, v.nombre) AS nombre,
    s.fob_usd,
    s.fob_usd / sum(s.fob_usd) OVER (PARTITION BY s.anio, s.dimension) AS participacion
FROM sumas AS s
LEFT JOIN dim_pais AS p ON s.dimension = 'pais' AND p.codigo = s.clave
LEFT JOIN dim_region AS r ON s.dimension = 'region' AND r.codigo = s.clave
LEFT JOIN dim_aduana AS a ON s.dimension = 'aduana' AND a.codigo = s.clave
LEFT JOIN dim_via_transporte AS v ON s.dimension = 'via_transporte' AND v.codigo = s.clave
ORDER BY s.anio, s.dimension, lugar;
