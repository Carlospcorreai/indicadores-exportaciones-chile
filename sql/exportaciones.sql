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

-- Límites de un registro atípico, en logaritmos: k veces el rango intercuartílico
-- fuera de los cuartiles, y entre minimo y maximo veces la mediana.
CREATE OR REPLACE MACRO fuera_de_limites(x, q1, m, q3, k, minimo, maximo) AS
    x < greatest(least(q1 - k * (q3 - q1), m - ln(minimo)), m - ln(maximo))
    OR x > least(greatest(q3 + k * (q3 - q1), m + ln(minimo)), m + ln(maximo));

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

-- atipico: motivo por el que un registro no sirve para medir su valor unitario
-- (METODOLOGIA_IVU.md, sección 7), o nulo. Sin tabla de límites no se marca nada.
CREATE OR REPLACE VIEW exportaciones AS
WITH filas AS (
    SELECT
        s.*,
        coalesce(c.categoria, 'Sin información') AS categoria,
        s.tipo_operacion IN ('202', '203') AS es_servicio,
        grupo_exportacion(s.codigo, c.categoria) AS grupo,
        coalesce(u.unidad_base, s.unidad, '') AS unidad_base,
        s.cantidad * coalesce(u.factor, 1) AS cantidad_base
    FROM salidas AS s
    LEFT JOIN clasificacion AS c
        ON c.codigo = s.codigo AND c.version = version_arancel(s.anio)
    LEFT JOIN conversiones AS u ON u.unidad = s.unidad
    WHERE s.tipo_operacion IN (SELECT tipo FROM tipos_exportacion)
),
comparadas AS (
    SELECT
        f.*, l.nivel AS ref_nivel, l.q1 AS ref_q1, l.mediana AS ref_mediana, l.q3 AS ref_q3,
        l.codigo IS NOT NULL AS evaluable,
        CASE WHEN l.codigo IS NOT NULL THEN ln(f.fob / f.cantidad_base) END AS ln_valor_unitario,
        CASE WHEN l.codigo IS NOT NULL AND f.fob_original > 0
             THEN ln(f.fob / f.fob_original) END AS ln_ajuste
    FROM filas AS f
    LEFT JOIN limites AS l
        ON l.codigo = f.codigo AND l.unidad_base = f.unidad_base
        AND l.anio = f.anio AND l.mes = f.mes
        AND NOT f.es_servicio AND f.fob > 0 AND f.cantidad_base > 0
)
SELECT
    *,
    CASE
        WHEN NOT evaluable THEN NULL
        WHEN unidad_base = '6' AND peso_bruto > 0
            AND cantidad_base > getvariable('neto_bruto_max') * peso_bruto
            THEN 'neto mayor que el bruto'
        WHEN abs(ln_ajuste) > ln(getvariable('ajuste_max'))
            AND abs(ln_valor_unitario - ref_mediana)
                > abs(ln_valor_unitario - ln_ajuste - ref_mediana)
            THEN 'ajuste de valor'
        WHEN fuera_de_limites(
            ln_valor_unitario, ref_q1, ref_mediana, ref_q3, getvariable('veces_rango'),
            getvariable('factor_min'), getvariable('factor_max')
        ) THEN 'valor unitario'
    END AS atipico
FROM comparadas;
