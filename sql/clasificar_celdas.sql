-- Agrega a cada celda su grupo de homogeneidad (A o B) y la marca de atípico.
CREATE OR REPLACE TABLE celdas_clasificadas AS
WITH homogeneidad AS (
    SELECT
        codigo,
        coalesce(sum(v0) FILTER (cv0 <= getvariable('cv_max')) / nullif(sum(v0), 0), 0) AS parte0,
        coalesce(sum(v1) FILTER (cv1 <= getvariable('cv_max')) / nullif(sum(v1), 0), 0) AS parte1
    FROM celdas
    WHERE motivo IS NULL
    GROUP BY codigo
),
relativos AS (
    SELECT codigo, pais, periodo, (v1 / q1) / (v0 / q0) AS r,
        count(*) OVER (PARTITION BY codigo) AS por_codigo,
        count(*) OVER (PARTITION BY left(codigo, 4)) AS por_partida
    FROM celdas
    WHERE estado = 'pareada'
),
agrupados AS (
    SELECT *, CASE
        WHEN por_codigo >= getvariable('min_celdas') THEN codigo
        WHEN por_partida >= getvariable('min_celdas') THEN left(codigo, 4)
        ELSE left(codigo, 2) END AS familia
    FROM relativos
),
-- Una familia usa todas las celdas de su nivel, no solo las que cayeron en ella.
familias AS (
    SELECT DISTINCT familia FROM agrupados
),
medianas AS (
    SELECT f.familia, median(r.r) AS rm
    FROM familias AS f JOIN relativos AS r ON starts_with(r.codigo, f.familia)
    GROUP BY f.familia
),
cuartiles AS (
    SELECT m.familia, m.rm,
        quantile_cont(CASE WHEN r.r < m.rm THEN 1 - m.rm / r.r ELSE r.r / m.rm - 1 END, 0.25) AS s1,
        quantile_cont(CASE WHEN r.r < m.rm THEN 1 - m.rm / r.r ELSE r.r / m.rm - 1 END, 0.75) AS s3
    FROM medianas AS m JOIN relativos AS r ON starts_with(r.codigo, m.familia)
    GROUP BY m.familia, m.rm
),
marcas AS (
    SELECT a.codigo, a.pais, a.periodo, a.familia,
        CASE WHEN a.r < q.rm THEN 1 - q.rm / a.r ELSE a.r / q.rm - 1 END AS s,
        greatest(-q.s1, getvariable('distancia_minima')) AS abajo,
        greatest(q.s3, getvariable('distancia_minima')) AS arriba
    FROM agrupados AS a JOIN cuartiles AS q USING (familia)
)
SELECT
    c.*,
    CASE WHEN c.motivo IS NOT NULL THEN 'C'
         WHEN least(h.parte0, h.parte1) >= getvariable('valor_homogeneo') THEN 'A'
         ELSE 'B' END AS homogeneidad,
    m.familia,
    m.s AS distancia,
    -- Distancia en múltiplos del cuartil: se marca si supera C.
    CASE WHEN m.s < 0 THEN -m.s / m.abajo ELSE m.s / m.arriba END AS multiplo,
    coalesce(CASE WHEN m.s < 0 THEN -m.s / m.abajo ELSE m.s / m.arriba END
        > getvariable('atipicos_c'), false) AS atipico
FROM celdas AS c
LEFT JOIN homogeneidad AS h ON c.motivo IS NULL AND h.codigo = c.codigo
LEFT JOIN marcas AS m
    ON c.estado = 'pareada' AND m.codigo = c.codigo AND m.pais = c.pais AND m.periodo = c.periodo;
