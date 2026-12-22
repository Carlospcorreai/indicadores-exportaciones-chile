-- Valor unitario por código, país, mes y unidad: suma de FOB / suma de cantidad.
-- Nunca se suman cantidades en unidades distintas.
SELECT
    anio,
    mes,
    codigo,
    pais,
    unidad,
    sum(fob) AS fob_usd,
    sum(cantidad) AS cantidad,
    sum(fob) / sum(cantidad) AS valor_unitario_usd
FROM exportaciones
WHERE NOT es_servicio AND cantidad > 0
GROUP BY anio, mes, codigo, pais, unidad
HAVING sum(fob) > 0
ORDER BY anio, mes, codigo, pais, unidad;
