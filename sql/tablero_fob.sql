-- Valor nominal por año y producto, y el de los mismos meses del año anterior.
-- Producto es la categoría del clasificador de Aduanas; el cobre va en tres partes.
WITH topes AS (
    SELECT anio, max(mes) AS tope FROM salidas GROUP BY anio
),
sectores AS (
    SELECT nivel_2 AS categoria, arg_max(nivel_1, version) AS sector FROM dim_producto GROUP BY ALL
),
mensual AS (
    SELECT anio, mes, CASE WHEN grupo = 'No cobre' THEN categoria ELSE grupo END AS producto,
        CASE WHEN grupo = 'No cobre' THEN 'No cobre' ELSE 'Cobre' END AS grupo,
        any_value(categoria) AS categoria, fsum(fob) AS fob
    FROM exportaciones GROUP BY ALL
),
periodos AS (
    SELECT anio, producto, grupo, categoria, fob, 0 AS previo FROM mensual
    UNION ALL
    SELECT m.anio + 1, m.producto, m.grupo, m.categoria, 0, m.fob
    FROM mensual AS m JOIN topes AS t ON t.anio = m.anio + 1 AND m.mes <= t.tope
)
SELECT p.anio, t.tope AS meses,
    CASE WHEN p.grupo = 'Cobre' THEN 'Cobre' WHEN s.sector = 'Otros Alimentos' THEN 'Otros alimentos'
        ELSE coalesce(s.sector, 'Sin información') END AS sector,
    p.producto,
    fsum(p.fob) AS fob_usd,
    fsum(p.previo) AS fob_mismos_meses_anio_anterior_usd
FROM periodos AS p
JOIN topes AS t USING (anio)
LEFT JOIN sectores AS s USING (categoria)
GROUP BY ALL ORDER BY ALL;
