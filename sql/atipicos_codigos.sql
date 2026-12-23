-- Registros atípicos por código: cuántos son y qué parte de su valor representan.
SELECT codigo, any_value(categoria ORDER BY anio DESC, mes DESC) AS categoria,
    count(*) AS registros, sum(fob) AS fob_usd,
    count(*) FILTER (atipico IS NOT NULL) AS registros_atipicos,
    sum(fob) FILTER (atipico IS NOT NULL) AS fob_atipico_usd
FROM exportaciones
WHERE evaluable
GROUP BY codigo
HAVING count(*) FILTER (atipico IS NOT NULL) > 0
ORDER BY codigo;
