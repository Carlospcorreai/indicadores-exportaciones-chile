-- Parte del valor vendido con precio por definir (modalidades 2, 3 y 4) que
-- todavía no trae ajuste: el valor ajustado es igual al original.
SELECT
    anio,
    CASE WHEN mes <= 6 THEN 1 ELSE 2 END AS semestre,
    CASE WHEN grupo = 'No cobre' THEN 'No cobre' ELSE 'Cobre' END AS grupo,
    sum(fob) AS fob_usd,
    coalesce(
        sum(fob) FILTER (modalidad_venta IN ('2', '3', '4') AND fob = fob_original), 0
    ) AS fob_provisorio_usd
FROM exportaciones
GROUP BY ALL
ORDER BY ALL;
