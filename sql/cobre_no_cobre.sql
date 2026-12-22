-- Exportaciones por grupo. El alambre de cobre es parte de "No cobre" y se
-- informa además por separado.
WITH detalle AS (
    SELECT anio, mes, grupo, fob, peso_bruto FROM exportaciones
    UNION ALL
    SELECT anio, mes, 'De los cuales: alambres de cobre', fob, peso_bruto
    FROM exportaciones
    WHERE categoria = 'Alambres de cobre'
)
SELECT anio, mes, grupo, sum(fob) AS fob_usd, sum(peso_bruto) AS peso_bruto_kg
FROM detalle
GROUP BY anio, mes, grupo
ORDER BY anio, mes, grupo;
