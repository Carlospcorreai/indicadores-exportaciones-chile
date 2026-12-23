-- Exportaciones sin los registros que cumplen las tres condiciones de
-- registros_inverosimiles (mismas reglas que inverosimiles.sql).
WITH medianas AS (
    SELECT anio, codigo, unidad, median(fob / cantidad) AS mediana
    FROM exportaciones
    WHERE fob > 0 AND cantidad > 0
    GROUP BY anio, codigo, unidad
)
SELECT e.*
FROM exportaciones AS e
LEFT JOIN medianas AS m
    ON m.anio = e.anio AND m.codigo = e.codigo AND m.unidad IS NOT DISTINCT FROM e.unidad
WHERE NOT coalesce(
    e.cantidad > 0
    AND e.fob >= getvariable('fob_minimo')
    AND e.fob / e.cantidad >= getvariable('veces_mediana') * m.mediana
    AND e.fob >= getvariable('veces_original') * e.fob_original,
    false
)
