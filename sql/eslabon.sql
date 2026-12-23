-- Filas de un eslabón (dos años): códigos llevados a su familia, solo los meses
-- que existen en el año actual y una sola clasificación, la del año actual.
CREATE OR REPLACE TABLE filas_ivu AS
WITH filas AS (
    SELECT * FROM origen_ivu
    WHERE anio IN (getvariable('anio_actual') - 1, getvariable('anio_actual'))
        AND mes <= (SELECT max(mes) FROM salidas WHERE anio = getvariable('anio_actual'))
)
SELECT
    e.* REPLACE (
        coalesce(f.familia, e.codigo) AS codigo,
        coalesce(c.grupo, e.grupo) AS grupo,
        coalesce(c.categoria, e.categoria) AS categoria
    ),
    e.codigo AS codigo_original,
    f.tipo AS tipo_familia
FROM filas AS e
LEFT JOIN familias AS f
    ON f.eslabon = getvariable('anio_actual') AND f.anio = e.anio AND f.codigo = e.codigo
LEFT JOIN clasificacion AS c
    ON c.codigo = coalesce(f.familia, e.codigo)
    AND c.version = version_arancel(getvariable('anio_actual'));
