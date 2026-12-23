-- Todas las exportaciones según la regla de registros atípicos, por año y grupo.
-- dato_alternativo: el que devuelve el registro a los límites de su producto.
WITH filas AS (
    SELECT
        anio, grupo, fob, atipico,
        CASE WHEN atipico IS NOT NULL THEN atipico
             WHEN ref_nivel IS NOT NULL THEN 'dentro de los límites'
             WHEN evaluable THEN 'menos registros que el mínimo'
             ELSE 'no evaluable' END AS resultado,
        CASE WHEN atipico IS NULL OR ref_nivel IS NULL THEN ''
             WHEN ln_valor_unitario > ref_mediana THEN 'sobre la mediana'
             ELSE 'bajo la mediana' END AS lado,
        ref_q1, ref_mediana, ref_q3,
        CASE WHEN atipico IS NOT NULL AND fob_original > 0
             THEN ln(fob_original / cantidad_base) END AS x_original,
        CASE WHEN atipico IS NOT NULL AND unidad_base = '6' AND peso_bruto > 0
             THEN ln(fob / peso_bruto) END AS x_bruto
    FROM exportaciones
),
con_dato AS (
    SELECT *,
        CASE
            WHEN atipico IS NULL THEN ''
            WHEN NOT fuera_de_limites(
                x_original, ref_q1, ref_mediana, ref_q3, getvariable('veces_rango'),
                getvariable('factor_min'), getvariable('factor_max')
            ) THEN 'valor original'
            WHEN NOT fuera_de_limites(
                x_bruto, ref_q1, ref_mediana, ref_q3, getvariable('veces_rango'),
                getvariable('factor_min'), getvariable('factor_max')
            ) THEN 'peso bruto'
            ELSE 'ninguno'
        END AS dato_alternativo
    FROM filas
)
SELECT anio, grupo, resultado, lado, dato_alternativo,
    count(*) AS registros, sum(fob) AS fob_usd
FROM con_dato
GROUP BY ALL
ORDER BY ALL;
