-- Exportaciones por año y grupo, y variación contra los mismos meses del año
-- anterior: el último año puede estar incompleto.
WITH topes AS (
    SELECT anio, max(mes) AS tope FROM salidas GROUP BY anio
),
detalle AS (
    SELECT anio, mes, grupo, fob, peso_bruto FROM exportaciones
    UNION ALL
    SELECT anio, mes, 'Total', fob, peso_bruto FROM exportaciones
),
mensual AS (
    SELECT anio, mes, grupo, sum(fob) AS fob, sum(peso_bruto) AS peso FROM detalle GROUP BY ALL
),
anual AS (
    SELECT anio, grupo, sum(fob) AS fob, sum(peso) AS peso FROM mensual GROUP BY ALL
),
previo AS (
    SELECT t.anio, m.grupo, sum(m.fob) AS fob, sum(m.peso) AS peso
    FROM topes AS t JOIN mensual AS m ON m.anio = t.anio - 1 AND m.mes <= t.tope
    GROUP BY ALL
)
SELECT
    a.anio, t.tope AS meses, a.grupo,
    a.fob AS fob_usd,
    a.peso AS peso_bruto_kg,
    p.fob AS fob_mismos_meses_anio_anterior_usd,
    a.fob / p.fob - 1 AS variacion_fob,
    a.peso / p.peso - 1 AS variacion_peso
FROM anual AS a
JOIN topes AS t USING (anio)
LEFT JOIN previo AS p USING (anio, grupo)
ORDER BY a.anio, a.grupo;
