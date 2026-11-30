-- ============================================================================
-- 02_seguridad_indices.sql | RBAC, Vista Regional, Índices y Vista Materializada
-- ============================================================================

-- 1. CREACIÓN DE ROLES (Idempotente)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'rol_etl_admin') THEN
        CREATE ROLE rol_etl_admin NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'rol_analista_bi') THEN
        CREATE ROLE rol_analista_bi NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'rol_gerente_regional') THEN
        CREATE ROLE rol_gerente_regional NOLOGIN;
    END IF;
END $$;

-- Rol 1: rol_etl_admin (Lectura/escritura total en Staging y DW)
GRANT USAGE, CREATE ON SCHEMA stg_bdv, dw_tdc TO rol_etl_admin;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA stg_bdv, dw_tdc TO rol_etl_admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA stg_bdv, dw_tdc TO rol_etl_admin;

-- Rol 2: rol_analista_bi (Solo lectura en DW, cero acceso a Staging)
REVOKE ALL ON SCHEMA stg_bdv FROM rol_analista_bi;
REVOKE ALL ON ALL TABLES IN SCHEMA stg_bdv FROM rol_analista_bi;
GRANT USAGE ON SCHEMA dw_tdc TO rol_analista_bi;
GRANT SELECT ON ALL TABLES IN SCHEMA dw_tdc TO rol_analista_bi;

-- Rol 3: rol_gerente_regional (Acceso restringido mediante vista filtrada por Región Capital)
CREATE OR REPLACE VIEW dw_tdc.vw_fact_asignacion_capital AS
SELECT f.*
FROM dw_tdc.fact_asignacion_tdc f
JOIN dw_tdc.dim_agencia_geo g ON f.sk_agencia_geo = g.sk_agencia_geo
WHERE g.region_bancaria_bdv = 'Capital';

REVOKE ALL ON SCHEMA stg_bdv FROM rol_gerente_regional;
REVOKE ALL ON dw_tdc.fact_asignacion_tdc FROM rol_gerente_regional;
GRANT USAGE ON SCHEMA dw_tdc TO rol_gerente_regional;
GRANT SELECT ON dw_tdc.vw_fact_asignacion_capital,
                dw_tdc.dim_tiempo,
                dw_tdc.dim_producto_tdc,
                dw_tdc.dim_canal_origen,
                dw_tdc.dim_agencia_geo,
                dw_tdc.dim_perfil_riesgo TO rol_gerente_regional;

-- 2. OPTIMIZACIÓN: ÍNDICES EN CLAVES FORÁNEAS Y SCD TIPO 2
CREATE INDEX idx_dim_cliente_nk_actual ON dw_tdc.dim_cliente (cedula_rif, es_registro_actual);
CREATE INDEX idx_fact_sk_tiempo_brin ON dw_tdc.fact_asignacion_tdc USING BRIN (sk_tiempo_solicitud);
CREATE INDEX idx_fact_sk_cliente ON dw_tdc.fact_asignacion_tdc (sk_cliente);
CREATE INDEX idx_fact_sk_producto ON dw_tdc.fact_asignacion_tdc (sk_producto_tdc);
CREATE INDEX idx_fact_sk_canal ON dw_tdc.fact_asignacion_tdc (sk_canal_origen);
CREATE INDEX idx_fact_sk_agencia ON dw_tdc.fact_asignacion_tdc (sk_agencia_geo);
CREATE INDEX idx_fact_sk_riesgo ON dw_tdc.fact_asignacion_tdc (sk_perfil_riesgo);

-- 3. VISTA MATERIALIZADA OLAP PARA CUBO EJECUTIVO
CREATE MATERIALIZED VIEW dw_tdc.cubo_colocacion_regional AS
SELECT
    t.anio,
    t.trimestre,
    g.region_bancaria_bdv,
    g.estado,
    p.franquicia,
    p.categoria,
    c.nombre_canal,
    COUNT(*) AS total_evaluaciones,
    SUM(f.flag_aprobada) AS total_aprobadas,
    ROUND(AVG(f.monto_cupo_aprobado_usd), 2) AS cupo_promedio_usd,
    ROUND(AVG(f.score_crediticio_interno), 1) AS score_promedio
FROM dw_tdc.fact_asignacion_tdc f
JOIN dw_tdc.dim_tiempo t ON f.sk_tiempo_solicitud = t.sk_tiempo
JOIN dw_tdc.dim_agencia_geo g ON f.sk_agencia_geo = g.sk_agencia_geo
JOIN dw_tdc.dim_producto_tdc p ON f.sk_producto_tdc = p.sk_producto_tdc
JOIN dw_tdc.dim_canal_origen c ON f.sk_canal_origen = c.sk_canal_origen
GROUP BY 1, 2, 3, 4, 5, 6, 7;

CREATE UNIQUE INDEX idx_cubo_regional_uniq
ON dw_tdc.cubo_colocacion_regional (anio, trimestre, region_bancaria_bdv, estado, franquicia, categoria, nombre_canal);