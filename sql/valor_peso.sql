-- Valor FOB (US$) y peso bruto (kg) por mes, y acumulado del año.
SELECT
    anio,
    mes,
    sum(fob) AS fob_usd,
    sum(peso_bruto) AS peso_bruto_kg,
    sum(sum(fob)) OVER (PARTITION BY anio ORDER BY mes) AS fob_acumulado_usd,
    sum(sum(peso_bruto)) OVER (PARTITION BY anio ORDER BY mes) AS peso_acumulado_kg
FROM exportaciones
GROUP BY anio, mes
ORDER BY anio, mes;
