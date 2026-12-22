-- Índice Herfindahl-Hirschman (0 a 1) por producto y destino, con y sin cobre.
WITH base AS (
    SELECT anio, 'Total' AS alcance, codigo, pais, fob FROM exportaciones
    UNION ALL
    SELECT anio, 'No cobre', codigo, pais, fob FROM exportaciones WHERE grupo = 'No cobre'
),
sumas AS (
    SELECT anio, alcance, 'producto' AS dimension, codigo AS clave, sum(fob) AS fob
    FROM base GROUP BY ALL
    UNION ALL
    SELECT anio, alcance, 'pais', pais, sum(fob) FROM base GROUP BY ALL
),
partes AS (
    SELECT *, fob / sum(fob) OVER (PARTITION BY anio, alcance, dimension) AS s FROM sumas
)
SELECT anio, alcance, dimension, sum(s * s) AS hhi, count(*) AS elementos
FROM partes
GROUP BY anio, alcance, dimension
ORDER BY anio, alcance, dimension;
