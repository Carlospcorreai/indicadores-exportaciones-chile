-- Valor, peso y precios sin ajustar del cobre refinado y los concentrados, por mes.
-- registro_*: el registro que más mueve el valor unitario del mes al excluirlo.
WITH filas AS (
    SELECT anio, mes, grupo AS producto, fob, fob_original, cantidad, peso_bruto, modalidad_venta
    FROM exportaciones
    WHERE grupo IN ('Cobre refinado', 'Concentrados de cobre') AND unidad = '6' AND cantidad > 0
),
meses AS (
    SELECT anio, mes, producto, fsum(fob) AS fob, fsum(fob_original) AS fob_original,
        fsum(cantidad) AS neto, fsum(peso_bruto) AS bruto,
        coalesce(fsum(fob) FILTER (modalidad_venta IN ('2', '3', '4') AND fob = fob_original), 0)
            AS sin_ajuste
    FROM filas GROUP BY ALL
),
influencia AS (
    SELECT anio, mes, producto, f.fob, f.cantidad,
        row_number() OVER (
            PARTITION BY anio, mes, producto
            ORDER BY abs(ln(((m.fob - f.fob) / (m.neto - f.cantidad)) / (m.fob / m.neto))) DESC,
                f.fob, f.cantidad
        ) AS lugar
    FROM filas AS f JOIN meses AS m USING (anio, mes, producto)
    WHERE m.neto > f.cantidad AND m.fob > f.fob
)
SELECT m.anio, m.mes, m.producto, m.fob, m.neto, m.bruto,
    m.fob / m.fob_original - 1 AS ajuste, m.sin_ajuste / m.fob AS parte_sin_ajuste,
    i.fob AS registro_fob, i.cantidad AS registro_neto
FROM meses AS m
LEFT JOIN influencia AS i
    ON i.anio = m.anio AND i.mes = m.mes AND i.producto = m.producto AND i.lugar = 1
ORDER BY m.producto, m.anio, m.mes;
