-- Variación contra el mismo mes del año anterior: V(t) / V(t-12) - 1.
WITH mensual AS (
    SELECT anio, mes, sum(fob) AS fob, sum(peso_bruto) AS peso
    FROM exportaciones
    GROUP BY anio, mes
)
SELECT
    a.anio,
    a.mes,
    a.fob / b.fob - 1 AS variacion_fob,
    a.peso / b.peso - 1 AS variacion_peso
FROM mensual AS a
JOIN mensual AS b ON b.anio = a.anio - 1 AND b.mes = a.mes
ORDER BY a.anio, a.mes;
