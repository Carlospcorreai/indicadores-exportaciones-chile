-- Combinaciones de código y país con valor positivo en uno solo de dos años
-- consecutivos. Sensible a los cambios de arancel.
WITH anual AS (
    SELECT anio, codigo, pais, sum(fob) AS fob
    FROM exportaciones
    WHERE NOT es_servicio
    GROUP BY anio, codigo, pais
    HAVING sum(fob) > 0
),
limites AS (SELECT min(anio) AS primero, max(anio) AS ultimo FROM anual)
SELECT a.anio, 'nuevo' AS estado, a.codigo, a.pais, a.fob AS fob_usd
FROM anual AS a, limites
WHERE a.anio > primero
    AND NOT EXISTS (
        SELECT 1 FROM anual AS b
        WHERE b.anio = a.anio - 1 AND b.codigo = a.codigo AND b.pais IS NOT DISTINCT FROM a.pais
    )
UNION ALL
SELECT a.anio + 1, 'discontinuado', a.codigo, a.pais, a.fob
FROM anual AS a, limites
WHERE a.anio < ultimo
    AND NOT EXISTS (
        SELECT 1 FROM anual AS b
        WHERE b.anio = a.anio + 1 AND b.codigo = a.codigo AND b.pais IS NOT DISTINCT FROM a.pais
    )
ORDER BY ALL;
