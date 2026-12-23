-- Sensibilidad: agrupa los códigos (ya en su familia) por sus primeros 6 dígitos.
-- Cada grupo toma una sola clasificación, la de su código con más valor.
CREATE OR REPLACE TABLE filas_ivu AS
WITH valores AS (
    SELECT left(codigo, 6) AS corto, grupo, categoria, sum(fob) AS fob
    FROM filas_ivu WHERE codigo IS NOT NULL AND atipico IS NULL GROUP BY ALL
),
principal AS (
    SELECT corto, grupo, categoria FROM valores
    QUALIFY row_number() OVER (PARTITION BY corto ORDER BY fob DESC NULLS LAST, categoria) = 1
)
SELECT f.* REPLACE (
        left(f.codigo, 6) AS codigo,
        coalesce(p.grupo, f.grupo) AS grupo,
        coalesce(p.categoria, f.categoria) AS categoria,
        CAST(NULL AS VARCHAR) AS tipo_familia
    )
FROM filas_ivu AS f LEFT JOIN principal AS p ON p.corto = left(f.codigo, 6);
