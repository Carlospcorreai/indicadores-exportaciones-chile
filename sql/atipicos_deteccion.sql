-- Poder de detección: parte de los registros normales que quedaría fuera de los límites
-- si su cantidad se multiplicara o dividiera por un factor. Cuenta solo la condición del
-- valor unitario. Los códigos con pocos registros no se detectan.
WITH filas AS (
    SELECT unnest(['Total', CASE WHEN grupo = 'No cobre' THEN grupo ELSE 'Cobre' END]) AS grupo,
        fob, ln_valor_unitario AS x, ref_q1, ref_mediana, ref_q3
    FROM exportaciones
    WHERE evaluable AND atipico IS NULL
),
pruebas AS (
    SELECT grupo, factor, fob,
        fuera_de_limites(
            x - ln(factor), ref_q1, ref_mediana, ref_q3, getvariable('veces_rango'),
            getvariable('factor_min'), getvariable('factor_max')
        ) AS multiplicada,
        fuera_de_limites(
            x + ln(factor), ref_q1, ref_mediana, ref_q3, getvariable('veces_rango'),
            getvariable('factor_min'), getvariable('factor_max')
        ) AS dividida
    FROM filas CROSS JOIN (SELECT unnest([2, 3, 5, 10, 20, 100, 1000]) AS factor)
)
SELECT grupo, factor,
    coalesce(sum(fob) FILTER (multiplicada), 0) / sum(fob) AS valor_si_se_multiplica,
    coalesce(sum(fob) FILTER (dividida), 0) / sum(fob) AS valor_si_se_divide,
    count(*) FILTER (multiplicada) / count(*) AS registros_si_se_multiplica,
    count(*) FILTER (dividida) / count(*) AS registros_si_se_divide
FROM pruebas
GROUP BY grupo, factor
ORDER BY grupo, factor;
