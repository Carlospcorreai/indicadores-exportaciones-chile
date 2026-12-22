-- Exportaciones: salidas con los tipos de operación oficiales y su categoría.
-- El clasificador depende del arancel vigente en cada año.
CREATE OR REPLACE VIEW exportaciones AS
WITH productos AS (
    SELECT
        version,
        codigo,
        -- La versión 2012 repite categorías con distintas mayúsculas.
        first_value(trim(nivel_2)) OVER (
            PARTITION BY lower(trim(nivel_2)) ORDER BY version DESC, trim(nivel_2)
        ) AS categoria
    FROM dim_producto
)
SELECT
    s.*,
    coalesce(p.categoria, 'Sin información') AS categoria,
    s.tipo_operacion IN ('202', '203') AS es_servicio,
    CASE
        WHEN s.codigo LIKE '74031%' THEN 'Cobre refinado'
        WHEN p.categoria = 'Minerales de cobre y sus concentrados' THEN 'Concentrados de cobre'
        WHEN p.categoria = 'Cobre' THEN 'Otro cobre'
        ELSE 'No cobre'
    END AS grupo
FROM salidas AS s
LEFT JOIN productos AS p
    ON p.codigo = s.codigo
    AND p.version = CASE WHEN s.anio < 2017 THEN 2012 WHEN s.anio < 2022 THEN 2017 ELSE 2022 END
WHERE s.tipo_operacion IN (SELECT tipo FROM tipos_exportacion);
