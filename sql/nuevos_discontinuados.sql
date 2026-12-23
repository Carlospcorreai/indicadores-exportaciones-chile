-- Combinaciones de código y país con valor positivo en uno solo de dos años
-- consecutivos, en los meses que existen en el año más reciente. En los cambios
-- de arancel se comparan familias, para no contar recodificaciones.
WITH topes AS (
    SELECT anio AS eslabon, max(mes) AS tope FROM salidas GROUP BY anio
    HAVING anio > (SELECT min(anio) FROM salidas)
),
filas AS (
    SELECT t.eslabon, e.* FROM exportaciones AS e JOIN topes AS t
        ON e.anio = t.eslabon AND e.mes <= t.tope
    UNION ALL
    SELECT t.eslabon, e.* FROM exportaciones AS e JOIN topes AS t
        ON e.anio = t.eslabon - 1 AND e.mes <= t.tope
),
anual AS (
    SELECT e.eslabon, e.anio, coalesce(f.familia, e.codigo) AS codigo, e.pais, sum(e.fob) AS fob
    FROM filas AS e
    LEFT JOIN familias AS f
        ON f.eslabon = e.eslabon AND f.anio = e.anio AND f.codigo = e.codigo
    WHERE NOT e.es_servicio
    GROUP BY ALL
    HAVING sum(e.fob) > 0
)
SELECT
    a.eslabon AS anio,
    CASE WHEN a.anio = a.eslabon THEN 'nuevo' ELSE 'discontinuado' END AS estado,
    a.codigo,
    a.pais,
    a.fob AS fob_usd
FROM anual AS a
WHERE NOT EXISTS (
    SELECT 1 FROM anual AS b
    WHERE b.eslabon = a.eslabon AND b.anio <> a.anio
        AND b.codigo IS NOT DISTINCT FROM a.codigo AND b.pais IS NOT DISTINCT FROM a.pais
)
ORDER BY ALL;
