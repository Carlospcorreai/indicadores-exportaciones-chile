-- Celdas del IVU para dos años. Lee la tabla filas_ivu, que ya trae el FOB y la
-- cantidad de la variante elegida, y devuelve una fila por celda con su estado.
-- Los registros atípicos forman una celda aparte, para que su valor no se pierda.
-- El trimestre se aplica solo a no cobre.
CREATE OR REPLACE TABLE celdas AS
WITH filas AS (
    SELECT
        f.codigo,
        CASE WHEN f.codigo IN (SELECT codigo FROM codigos_sin_pais) THEN 'TODOS'
             ELSE coalesce(f.pais, '') END AS pais,
        CASE WHEN getvariable('frecuencia') = 'anio' THEN 0
             WHEN getvariable('frecuencia') = 'trimestre' AND f.grupo = 'No cobre'
                 THEN (f.mes + 2) // 3
             ELSE f.mes END AS periodo,
        f.es_servicio,
        f.grupo,
        f.categoria,
        f.atipico IS NOT NULL AS es_atipico,
        f.anio = getvariable('anio_actual') AS actual,
        f.fob,
        f.peso_bruto,
        coalesce(c.unidad_base, f.unidad, '') AS unidad,
        f.cantidad * coalesce(c.factor, 1) AS cantidad
    FROM filas_ivu AS f
    LEFT JOIN conversiones AS c ON c.unidad = f.unidad
    WHERE f.fob IS NOT NULL
        AND f.anio IN (getvariable('anio_anterior'), getvariable('anio_actual'))
),
sumas AS (
    SELECT
        codigo, pais, periodo, es_servicio, grupo, categoria, es_atipico,
        sum(fob) FILTER (NOT actual) AS v0,
        sum(fob) FILTER (actual) AS v1,
        sum(cantidad) FILTER (NOT actual) AS n0,
        sum(cantidad) FILTER (actual) AS n1,
        sum(peso_bruto) FILTER (NOT actual) AS k0,
        sum(peso_bruto) FILTER (actual) AS k1,
        count(DISTINCT unidad) AS unidades,
        bool_or(coalesce(cantidad, 0) <= 0) AS falta_cantidad,
        bool_or(coalesce(peso_bruto, 0) <= 0) AS falta_peso,
        -- Dispersión de los valores unitarios de las filas de la celda.
        stddev_samp(fob / cantidad) FILTER (NOT actual AND fob > 0 AND cantidad > 0)
            / avg(fob / cantidad) FILTER (NOT actual AND fob > 0 AND cantidad > 0) AS cv0,
        stddev_samp(fob / cantidad) FILTER (actual AND fob > 0 AND cantidad > 0)
            / avg(fob / cantidad) FILTER (actual AND fob > 0 AND cantidad > 0) AS cv1
    FROM filas
    GROUP BY codigo, pais, periodo, es_servicio, grupo, categoria, es_atipico
),
motivos AS (
    SELECT
        *,
        bool_or(v0 IS NOT NULL) OVER (PARTITION BY codigo, es_servicio)
            AND bool_or(v1 IS NOT NULL) OVER (PARTITION BY codigo, es_servicio) AS codigo_en_ambos,
        CASE
            WHEN es_servicio THEN 'servicio'
            WHEN codigo IS NULL THEN 'sin código'
            WHEN left(codigo, 2) IN (SELECT capitulo FROM capitulos_grupo_c) THEN 'grupo C'
            WHEN es_atipico THEN 'registro atípico'
            WHEN unidades > 1 THEN 'unidades distintas'
            WHEN falta_cantidad AND falta_peso THEN 'sin cantidad'
            WHEN v0 <= 0 OR v1 <= 0 THEN 'valor no positivo'
        END AS motivo,
        -- La cantidad cambió de medida: su razón con el peso bruto y el valor unitario
        -- saltan entre años, y el valor por kilo bruto no.
        CASE WHEN NOT falta_cantidad AND NOT falta_peso AND v0 > 0 AND v1 > 0
             THEN abs(ln((n1 / k1) / (n0 / k0))) > ln(getvariable('cambio_medida'))
                 AND abs(ln((v1 / n1) / (v0 / n0))) > ln(getvariable('cambio_medida'))
                 AND abs(ln((v1 / k1) / (v0 / k0))) < ln(getvariable('cambio_medida'))
             ELSE false END AS cambia_medida
    FROM sumas
)
SELECT
    codigo, pais, periodo, grupo, categoria, v0, v1,
    -- El peso bruto reemplaza a la cantidad, en ambos años, solo si falta o si
    -- cambió de medida.
    CASE WHEN falta_cantidad OR cambia_medida THEN k0 ELSE n0 END AS q0,
    CASE WHEN falta_cantidad OR cambia_medida THEN k1 ELSE n1 END AS q1,
    (falta_cantidad OR cambia_medida) AND motivo IS NULL AS usa_peso_bruto,
    cambia_medida AND motivo IS NULL AS cambia_medida,
    cv0, cv1, motivo,
    CASE
        WHEN motivo = 'registro atípico' THEN 'registro atípico'
        WHEN motivo IS NOT NULL THEN 'no descomponible'
        WHEN v0 IS NOT NULL AND v1 IS NOT NULL THEN 'pareada'
        WHEN codigo_en_ambos THEN 'sin celda comparable'
        ELSE 'nuevo o discontinuado'
    END AS estado
FROM motivos;
