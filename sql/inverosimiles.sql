-- Registros con valor unitario inverosímil. Se listan; no se corrigen.
-- marcado: cumple las tres condiciones. El resto queda para revisión.
WITH medianas AS (
    SELECT anio, codigo, unidad, median(fob / cantidad) AS mediana, count(*) AS filas
    FROM exportaciones
    WHERE fob > 0 AND cantidad > 0
    GROUP BY anio, codigo, unidad
)
SELECT
    e.anio, e.mes, e.codigo, e.pais, e.aduana, e.modalidad_venta, e.grupo, e.categoria,
    e.unidad, e.cantidad, e.fob_original, e.fob,
    e.fob / e.cantidad AS valor_unitario_usd,
    m.mediana AS mediana_codigo_usd,
    m.filas AS filas_codigo,
    e.fob / e.cantidad / m.mediana AS veces_mediana,
    e.fob / nullif(e.fob_original, 0) AS veces_original,
    e.fob >= getvariable('veces_original') * e.fob_original AS marcado
FROM exportaciones AS e
JOIN medianas AS m
    ON m.anio = e.anio AND m.codigo = e.codigo AND m.unidad IS NOT DISTINCT FROM e.unidad
WHERE e.cantidad > 0
    AND e.fob >= getvariable('fob_minimo')
    AND e.fob / e.cantidad >= getvariable('veces_mediana') * m.mediana
ORDER BY e.anio, e.fob DESC, e.codigo, e.pais;
