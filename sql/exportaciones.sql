-- Exportaciones: salidas con los tipos de operación oficiales y su categoría.
-- El clasificador depende del arancel vigente en cada año.
CREATE OR REPLACE MACRO version_arancel(a) AS
    CASE WHEN a < 2017 THEN 2012 WHEN a < 2022 THEN 2017 ELSE 2022 END;

CREATE OR REPLACE MACRO grupo_exportacion(codigo, categoria) AS
    CASE
        WHEN codigo LIKE '74031%' THEN 'Cobre refinado'
        WHEN categoria = 'Minerales de cobre y sus concentrados' THEN 'Concentrados de cobre'
        WHEN categoria = 'Cobre' THEN 'Otro cobre'
        ELSE 'No cobre'
    END;

CREATE OR REPLACE VIEW clasificacion AS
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
SELECT version, codigo, categoria, grupo_exportacion(codigo, categoria) AS grupo FROM productos;

CREATE OR REPLACE VIEW exportaciones AS
SELECT
    s.*,
    coalesce(c.categoria, 'Sin información') AS categoria,
    s.tipo_operacion IN ('202', '203') AS es_servicio,
    grupo_exportacion(s.codigo, c.categoria) AS grupo
FROM salidas AS s
LEFT JOIN clasificacion AS c
    ON c.codigo = s.codigo AND c.version = version_arancel(s.anio)
WHERE s.tipo_operacion IN (SELECT tipo FROM tipos_exportacion);
