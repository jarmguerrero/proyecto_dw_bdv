-- ============================================================================
-- 01_ddl_dw.sql | Data Warehouse Asignación Inteligente TDC - Banco de Venezuela
-- ============================================================================
DROP SCHEMA IF EXISTS stg_bdv CASCADE;
DROP SCHEMA IF EXISTS dw_tdc CASCADE;

CREATE SCHEMA stg_bdv;
CREATE SCHEMA dw_tdc;

-- 1. CAPA STAGING (3 Fuentes de Origen + Tabla de Calidad)
CREATE TABLE stg_bdv.stg_core_pasivos (
    cedula_rif VARCHAR(25),
    saldo_promedio_pasivos_usd NUMERIC(14,2),
    volumen_movimientos_mes_usd NUMERIC(14,2),
    frecuencia_transacciones_mes INT,
    antiguedad_bdv_meses INT
);

CREATE TABLE stg_bdv.stg_clientes_riesgo (
    cedula_rif VARCHAR(25),
    nombre_completo VARCHAR(120),
    rango_etario VARCHAR(25),
    genero VARCHAR(5),
    segmento_ingresos VARCHAR(30),
    codigo_agencia VARCHAR(20),
    score_crediticio_interno INT,
    categoria_sudeban VARCHAR(10),
    historial_mora_12m INT
);

CREATE TABLE stg_bdv.stg_evaluaciones_tdc (
    id_evaluacion_nk VARCHAR(30),
    fecha_solicitud VARCHAR(20),
    cedula_rif VARCHAR(25),
    codigo_producto VARCHAR(20),
    codigo_canal VARCHAR(20),
    codigo_agencia VARCHAR(20),
    monto_cupo_solicitado_usd NUMERIC(12,2),
    monto_cupo_aprobado_usd NUMERIC(12,2),
    probabilidad_incumplimiento_pd NUMERIC(5,4),
    flag_aprobada SMALLINT,
    flag_activada_30d SMALLINT
);

CREATE TABLE stg_bdv.stg_errores_calidad (
    id_error SERIAL PRIMARY KEY,
    fecha_registro TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    fuente VARCHAR(50),
    registro_nk VARCHAR(50),
    motivo VARCHAR(200)
);

-- 2. DIMENSIONES DEL DATA WAREHOUSE (Con Miembro Desconocido sk = -1)
CREATE TABLE dw_tdc.dim_tiempo (
    sk_tiempo INT PRIMARY KEY,
    fecha_calendario DATE NOT NULL,
    anio INT NOT NULL,
    trimestre INT NOT NULL,
    mes INT NOT NULL,
    nombre_mes VARCHAR(15) NOT NULL,
    dia_semana VARCHAR(15) NOT NULL
);
INSERT INTO dw_tdc.dim_tiempo VALUES (-1, '1900-01-01', 1900, 1, 1, 'Desconocido', 'Desconocido');

CREATE TABLE dw_tdc.dim_cliente (
    sk_cliente SERIAL PRIMARY KEY,
    cedula_rif VARCHAR(15) NOT NULL,
    nombre_completo VARCHAR(120) NOT NULL,
    rango_etario VARCHAR(25) NOT NULL,
    genero CHAR(1) NOT NULL,
    segmento_ingresos VARCHAR(30) NOT NULL,
    antiguedad_bdv_meses INT DEFAULT 0,
    saldo_promedio_pasivos_usd NUMERIC(14,2) DEFAULT 0.00,
    nivel_movilizacion VARCHAR(20) NOT NULL,
    fecha_inicio_vigencia DATE NOT NULL,
    fecha_fin_vigencia DATE DEFAULT '9999-12-31',
    es_registro_actual BOOLEAN DEFAULT TRUE
);
INSERT INTO dw_tdc.dim_cliente (sk_cliente, cedula_rif, nombre_completo, rango_etario, genero, segmento_ingresos, nivel_movilizacion, fecha_inicio_vigencia)
VALUES (-1, 'DESCONOCIDO', 'Cliente No Identificado', 'N/A', 'X', 'Sin Clasificar', 'Inactivo', '1900-01-01');

CREATE TABLE dw_tdc.dim_producto_tdc (
    sk_producto_tdc SERIAL PRIMARY KEY,
    codigo_producto VARCHAR(20) UNIQUE NOT NULL,
    franquicia VARCHAR(20) NOT NULL,
    categoria VARCHAR(25) NOT NULL,
    tasa_interes_anual NUMERIC(5,2) NOT NULL
);
INSERT INTO dw_tdc.dim_producto_tdc VALUES
(-1, 'DESC', 'Desconocida', 'Sin Categoría', 0.00),
(1, 'VISA-CLAS', 'Visa', 'Clásica', 36.00),
(2, 'MC-DOR', 'Mastercard', 'Dorada', 34.00),
(3, 'VISA-PLAT', 'Visa', 'Platinum', 31.00),
(4, 'MC-BLACK', 'Mastercard', 'Black', 28.00);

CREATE TABLE dw_tdc.dim_canal_origen (
    sk_canal_origen SERIAL PRIMARY KEY,
    codigo_canal VARCHAR(20) UNIQUE NOT NULL,
    nombre_canal VARCHAR(40) NOT NULL,
    tipo_originacion VARCHAR(35) NOT NULL
);
INSERT INTO dw_tdc.dim_canal_origen VALUES
(-1, 'DESC', 'Canal Desconocido', 'No Definido'),
(1, 'APP-BDV', 'App BDV', 'Asignación Digital Directa'),
(2, 'BDV-WEB', 'BDVenlínea', 'Preaprobada en Portal'),
(3, 'TAQUILLA', 'Taquilla Agencia', 'Solicitud Presencial');

CREATE TABLE dw_tdc.dim_agencia_geo (
    sk_agencia_geo SERIAL PRIMARY KEY,
    codigo_agencia VARCHAR(20) UNIQUE NOT NULL,
    nombre_agencia VARCHAR(80) NOT NULL,
    estado VARCHAR(40) NOT NULL,
    region_bancaria_bdv VARCHAR(30) NOT NULL
);
INSERT INTO dw_tdc.dim_agencia_geo VALUES
(-1, 'DESC', 'Agencia Desconocida', 'Sin Estado', 'Sin Región'),
(1, 'AG-001', 'Oficina Principal Caracas', 'Distrito Capital', 'Capital'),
(2, 'AG-002', 'Agencia Guarenas Plaza', 'Miranda', 'Capital'),
(3, 'AG-010', 'Agencia Valencia Centro', 'Carabobo', 'Central'),
(4, 'AG-020', 'Agencia Maracaibo Bella Vista', 'Zulia', 'Occidental'),
(5, 'AG-030', 'Agencia Puerto La Cruz', 'Anzoátegui', 'Oriental');

CREATE TABLE dw_tdc.dim_perfil_riesgo (
    sk_perfil_riesgo SERIAL PRIMARY KEY,
    categoria_sudeban VARCHAR(10) UNIQUE NOT NULL,
    nivel_riesgo VARCHAR(25) NOT NULL,
    dictamen_motor VARCHAR(30) NOT NULL
);
INSERT INTO dw_tdc.dim_perfil_riesgo VALUES
(-1, 'X', 'No Evaluado', 'Revisión Manual'),
(1, 'A', 'Riesgo Normal (Bajo)', 'Aprobado Automático'),
(2, 'B', 'Riesgo Potencial (Medio)', 'Aprobado con Tope'),
(3, 'C', 'Riesgo Deficiente (Alto)', 'Rechazado / Garantizada');

-- 3. TABLA DE HECHOS PARTICIONADA POR RANGO DE FECHAS
CREATE TABLE dw_tdc.fact_asignacion_tdc (
    sk_asignacion BIGSERIAL,
    id_evaluacion_nk VARCHAR(30) NOT NULL,
    sk_tiempo_solicitud INT NOT NULL REFERENCES dw_tdc.dim_tiempo(sk_tiempo),
    sk_cliente INT NOT NULL REFERENCES dw_tdc.dim_cliente(sk_cliente),
    sk_producto_tdc INT NOT NULL REFERENCES dw_tdc.dim_producto_tdc(sk_producto_tdc),
    sk_canal_origen INT NOT NULL REFERENCES dw_tdc.dim_canal_origen(sk_canal_origen),
    sk_agencia_geo INT NOT NULL REFERENCES dw_tdc.dim_agencia_geo(sk_agencia_geo),
    sk_perfil_riesgo INT NOT NULL REFERENCES dw_tdc.dim_perfil_riesgo(sk_perfil_riesgo),
    monto_cupo_solicitado_usd NUMERIC(12,2) NOT NULL,
    monto_cupo_aprobado_usd NUMERIC(12,2) NOT NULL,
    cupo_sugerido_dw_usd NUMERIC(12,2) NOT NULL,
    score_crediticio_interno INT NOT NULL,
    probabilidad_incumplimiento_pd NUMERIC(5,4) NOT NULL,
    flag_aprobada SMALLINT NOT NULL CHECK (flag_aprobada IN (0,1)),
    flag_activada_30d SMALLINT DEFAULT 0 CHECK (flag_activada_30d IN (0,1)),
    PRIMARY KEY (sk_asignacion, sk_tiempo_solicitud),
    UNIQUE (id_evaluacion_nk, sk_tiempo_solicitud)
) PARTITION BY RANGE (sk_tiempo_solicitud);

CREATE TABLE dw_tdc.fact_asignacion_tdc_2025 PARTITION OF dw_tdc.fact_asignacion_tdc
    FOR VALUES FROM (20250101) TO (20260101);

CREATE TABLE dw_tdc.fact_asignacion_tdc_2026 PARTITION OF dw_tdc.fact_asignacion_tdc
    FOR VALUES FROM (20260101) TO (20270101);

CREATE TABLE dw_tdc.fact_asignacion_tdc_default PARTITION OF dw_tdc.fact_asignacion_tdc DEFAULT;

-- 4. TABLA DE AUDITORÍA ETL
CREATE TABLE dw_tdc.log_cargas_etl (
    id_carga SERIAL PRIMARY KEY,
    fecha_ejecucion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    tipo_carga VARCHAR(20) NOT NULL,
    filas_extraidas INT NOT NULL,
    filas_insertadas INT NOT NULL,
    filas_actualizadas INT NOT NULL,
    estado VARCHAR(15) NOT NULL CHECK (estado IN ('EXITO', 'ERROR')),
    detalle_mensaje TEXT
);