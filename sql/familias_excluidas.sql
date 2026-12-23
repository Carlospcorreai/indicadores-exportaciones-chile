-- Familias con varios códigos que no se pueden sumar: sus códigos usan unidades
-- principales distintas, o la familia no cumple el grupo A. La prueba del grupo A
-- se aplica a los tipos de familia de la tabla familias_con_prueba.
CREATE OR REPLACE TABLE familias_excluidas AS
WITH unidades AS (
    SELECT f.codigo AS familia, f.anio, f.codigo_original, f.tipo_familia,
        coalesce(c.unidad_base, f.unidad, '') AS unidad, sum(f.fob) AS fob
    FROM filas_ivu AS f LEFT JOIN conversiones AS c ON c.unidad = f.unidad
    WHERE f.tipo_familia <> '1 a 1' AND NOT f.es_servicio AND f.atipico IS NULL
    GROUP BY ALL
),
principal AS (
    SELECT familia, arg_max(unidad, fob) AS unidad
    FROM unidades GROUP BY familia, anio, codigo_original
),
mezcladas AS (
    SELECT familia FROM principal GROUP BY familia HAVING count(DISTINCT unidad) > 1
)
SELECT DISTINCT
    c.codigo AS familia,
    CASE WHEN c.codigo IN (SELECT familia FROM mezcladas) THEN 'familia con unidades distintas'
         ELSE 'familia heterogénea' END AS motivo
FROM celdas_clasificadas AS c
WHERE c.motivo IS NULL
    AND c.codigo IN (SELECT familia FROM unidades)
    AND (
        c.codigo IN (SELECT familia FROM mezcladas)
        OR (
            c.homogeneidad = 'B'
            AND c.codigo IN (
                SELECT familia FROM unidades
                WHERE tipo_familia IN (SELECT tipo FROM familias_con_prueba)
            )
        )
    );
