-- ============================================================================
-- 03_consultas_olap.sql | 5 Consultas Analíticas OLAP + Conciliación 100%
-- ============================================================================

-- Q1 (ROLLUP): Colocación jerárquica por Región Bancaria, Estado y Agencia
SELECT
    COALESCE(g.region_bancaria_bdv, 'TOTAL NACIONAL') AS region,
    COALESCE(g.estado, 'Subtotal Región') AS estado,
    COALESCE(g.nombre_agencia, 'Subtotal Estado') AS agencia,
    COUNT(*) AS evaluaciones,
    SUM(f.flag_aprobada) AS aprobadas,
    SUM(f.monto_cupo_aprobado_usd) AS cupo_total_usd
FROM dw_tdc.fact_asignacion_tdc f
JOIN dw_tdc.dim_agencia_geo g ON f.sk_agencia_geo = g.sk_agencia_geo
GROUP BY ROLLUP (g.region_bancaria_bdv, g.estado, g.nombre_agencia)
ORDER BY g.region_bancaria_bdv NULLS LAST, g.estado NULLS LAST;

-- Q2 (CUBE): Análisis cruzado por Franquicia, Categoría TDC y Canal Digital
SELECT
    COALESCE(p.franquicia, 'Todas Franquicias') AS franquicia,
    COALESCE(p.categoria, 'Todas Categorías') AS categoria,
    COALESCE(c.nombre_canal, 'Todos Canales') AS canal,
    SUM(f.flag_aprobada) AS tarjetas_aprobadas,
    ROUND(AVG(f.monto_cupo_aprobado_usd), 2) AS cupo_promedio_usd
FROM dw_tdc.fact_asignacion_tdc f
JOIN dw_tdc.dim_producto_tdc p ON f.sk_producto_tdc = p.sk_producto_tdc
JOIN dw_tdc.dim_canal_origen c ON f.sk_canal_origen = c.sk_canal_origen
GROUP BY CUBE (p.franquicia, p.categoria, c.nombre_canal);

-- Q3 (Ventana - Acumulado Corrido y Variación Mensual con LAG): Evolución de Cupos
WITH mensual AS (
    SELECT
        t.anio,
        t.mes,
        t.nombre_mes,
        SUM(f.monto_cupo_aprobado_usd) AS cupo_mes_usd
    FROM dw_tdc.fact_asignacion_tdc f
    JOIN dw_tdc.dim_tiempo t ON f.sk_tiempo_solicitud = t.sk_tiempo
    GROUP BY t.anio, t.mes, t.nombre_mes
)
SELECT
    anio,
    nombre_mes,
    cupo_mes_usd,
    SUM(cupo_mes_usd) OVER (PARTITION BY anio ORDER BY mes) AS acumulado_anual_usd,
    cupo_mes_usd - LAG(cupo_mes_usd, 1, 0) OVER (PARTITION BY anio ORDER BY mes) AS variacion_vs_mes_anterior_usd
FROM mensual
ORDER BY anio, mes;

-- Q4 (Ventana - RANK por Región): Ranking de Eficiencia de Agencias por Región
SELECT
    g.region_bancaria_bdv,
    g.nombre_agencia,
    SUM(f.monto_cupo_aprobado_usd) AS colocacion_usd,
    RANK() OVER (PARTITION BY g.region_bancaria_bdv ORDER BY SUM(f.monto_cupo_aprobado_usd) DESC) AS ranking_regional
FROM dw_tdc.fact_asignacion_tdc f
JOIN dw_tdc.dim_agencia_geo g ON f.sk_agencia_geo = g.sk_agencia_geo
GROUP BY g.region_bancaria_bdv, g.nombre_agencia;

-- Q5 (Ventana - NTILE + Auditoría Falsos Positivos/Negativos): Coherencia de Asignación
SELECT
    c.cedula_rif,
    c.nombre_completo,
    c.nivel_movilizacion,
    c.saldo_promedio_pasivos_usd,
    f.monto_cupo_aprobado_usd,
    f.cupo_sugerido_dw_usd,
    NTILE(4) OVER (ORDER BY c.saldo_promedio_pasivos_usd DESC) AS cuartil_liquidez,
    CASE
        WHEN f.flag_aprobada = 1 AND f.cupo_sugerido_dw_usd = 0 THEN 'Falso Positivo (Cuenta Inactiva)'
        WHEN f.flag_aprobada = 0 AND f.cupo_sugerido_dw_usd > 0 THEN 'Falso Negativo (Alto Flujo sin TDC)'
        ELSE 'Asignación Coherente'
    END AS diagnostico_dw
FROM dw_tdc.fact_asignacion_tdc f
JOIN dw_tdc.dim_cliente c ON f.sk_cliente = c.sk_cliente;

-- ============================================================================
-- PRUEBA DE CONCILIACIÓN AL 100% (Último Lote Staging vs. Hechos DW)
-- ============================================================================
SELECT
    (SELECT COUNT(*) FROM stg_bdv.stg_evaluaciones_tdc) AS filas_origen_staging,
    (SELECT COUNT(*) FROM dw_tdc.fact_asignacion_tdc f
     WHERE f.id_evaluacion_nk IN (SELECT id_evaluacion_nk FROM stg_bdv.stg_evaluaciones_tdc)) AS filas_cargadas_dw,
    (SELECT COALESCE(SUM(monto_cupo_aprobado_usd),0) FROM stg_bdv.stg_evaluaciones_tdc) AS monto_origen_usd,
    (SELECT COALESCE(SUM(monto_cupo_aprobado_usd),0) FROM dw_tdc.fact_asignacion_tdc f
     WHERE f.id_evaluacion_nk IN (SELECT id_evaluacion_nk FROM stg_bdv.stg_evaluaciones_tdc)) AS monto_dw_usd;