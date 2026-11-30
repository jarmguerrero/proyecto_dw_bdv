import os
import pandas as pd

def crear_estructura_csv(forzar: bool = False):
    os.makedirs("data/inicial", exist_ok=True)
    os.makedirs("data/incremental", exist_ok=True)

    ruta_control = "data/inicial/fuente_evaluaciones_tdc.csv"
    if os.path.exists(ruta_control) and not forzar:
        resp = input("Los archivos CSV ya existen. ¿Deseas restaurarlos y sobrescribir tus cambios? (s/n): ").strip().lower()
        if resp != "s":
            print("Operación cancelada. Tus archivos CSV actuales se mantienen intactos.")
            return

    # =========================================================================
    # CARGA INICIAL (3 Fuentes consolidadas del BDV)
    # =========================================================================
    pd.DataFrame([
        {"cedula_rif": "v-27111215", "saldo_promedio_pasivos_usd": 3200.50, "volumen_movimientos_mes_usd": 4500.00, "frecuencia_transacciones_mes": 42, "antiguedad_bdv_meses": 48},
        {"cedula_rif": "V-27472932", "saldo_promedio_pasivos_usd": 1400.00, "volumen_movimientos_mes_usd": 1850.00, "frecuencia_transacciones_mes": 28, "antiguedad_bdv_meses": 36},
        {"cedula_rif": "V-29640544", "saldo_promedio_pasivos_usd": 45.00,   "volumen_movimientos_mes_usd": 60.00,   "frecuencia_transacciones_mes": 3,  "antiguedad_bdv_meses": 8},
        {"cedula_rif": "V-15890123", "saldo_promedio_pasivos_usd": 5100.00, "volumen_movimientos_mes_usd": 6200.00, "frecuencia_transacciones_mes": 55, "antiguedad_bdv_meses": 72},
        {"cedula_rif": "E-82345671", "saldo_promedio_pasivos_usd": 950.00,  "volumen_movimientos_mes_usd": 1200.00, "frecuencia_transacciones_mes": 19, "antiguedad_bdv_meses": 24},
    ]).to_csv("data/inicial/fuente_core_pasivos.csv", index=False, encoding="utf-8-sig")

    pd.DataFrame([
        {"cedula_rif": "V27111215",  "nombre_completo": "Bryan Moncada",  "rango_etario": "26-35", "genero": "M", "segmento_ingresos": "Alto",  "codigo_agencia": "AG-001", "score_crediticio_interno": 790, "categoria_sudeban": "A", "historial_mora_12m": 0},
        {"cedula_rif": "V-27472932", "nombre_completo": "Eider Florian",  "rango_etario": "26-35", "genero": "M", "segmento_ingresos": "Medio", "codigo_agencia": "AG-002", "score_crediticio_interno": 710, "categoria_sudeban": "A", "historial_mora_12m": 0},
        {"cedula_rif": "V-29640544", "nombre_completo": "Jorge Guerrero", "rango_etario": "18-25", "genero": "M", "segmento_ingresos": "Bajo",  "codigo_agencia": "AG-010", "score_crediticio_interno": 540, "categoria_sudeban": "C", "historial_mora_12m": 2},
        {"cedula_rif": "V-15890123", "nombre_completo": "María Pérez",    "rango_etario": "36-50", "genero": "F", "segmento_ingresos": "Élite", "codigo_agencia": "AG-020", "score_crediticio_interno": 830, "categoria_sudeban": "A", "historial_mora_12m": 0},
        {"cedula_rif": "E-82345671", "nombre_completo": "Carlos Gómez",   "rango_etario": "36-50", "genero": "M", "segmento_ingresos": "Medio", "codigo_agencia": "AG-030", "score_crediticio_interno": 660, "categoria_sudeban": "B", "historial_mora_12m": 0},
    ]).to_csv("data/inicial/fuente_clientes_riesgo.csv", index=False, encoding="utf-8-sig")

    pd.DataFrame([
        {"id_evaluacion_nk": "EVAL-1001", "fecha_solicitud": "2026-09-15", "cedula_rif": "V-27111215", "codigo_producto": "VISA-PLAT", "codigo_canal": "APP-BDV",  "codigo_agencia": "AG-001", "monto_cupo_solicitado_usd": 3000, "monto_cupo_aprobado_usd": 3000, "probabilidad_incumplimiento_pd": 0.0120, "flag_aprobada": 1, "flag_activada_30d": 1},
        {"id_evaluacion_nk": "EVAL-1002", "fecha_solicitud": "2026-09-20", "cedula_rif": "V-27472932", "codigo_producto": "MC-DOR",    "codigo_canal": "BDV-WEB",  "codigo_agencia": "AG-002", "monto_cupo_solicitado_usd": 1200, "monto_cupo_aprobado_usd": 1000, "probabilidad_incumplimiento_pd": 0.0250, "flag_aprobada": 1, "flag_activada_30d": 1},
        {"id_evaluacion_nk": "EVAL-1003", "fecha_solicitud": "2026-10-05", "cedula_rif": "V-29640544", "codigo_producto": "VISA-CLAS", "codigo_canal": "APP-BDV",  "codigo_agencia": "AG-010", "monto_cupo_solicitado_usd": 500,  "monto_cupo_aprobado_usd": 500,  "probabilidad_incumplimiento_pd": 0.1450, "flag_aprobada": 1, "flag_activada_30d": 0},
        {"id_evaluacion_nk": "EVAL-1004", "fecha_solicitud": "2026-10-12", "cedula_rif": "V-15890123", "codigo_producto": "MC-BLACK",  "codigo_canal": "APP-BDV",  "codigo_agencia": "AG-020", "monto_cupo_solicitado_usd": 5000, "monto_cupo_aprobado_usd": 0,    "probabilidad_incumplimiento_pd": 0.0080, "flag_aprobada": 0, "flag_activada_30d": 0},
        {"id_evaluacion_nk": "EVAL-1005", "fecha_solicitud": "2026-10-18", "cedula_rif": "E-82345671", "codigo_producto": "VISA-CLAS", "codigo_canal": "TAQUILLA", "codigo_agencia": "AG-999", "monto_cupo_solicitado_usd": 800,  "monto_cupo_aprobado_usd": 600,  "probabilidad_incumplimiento_pd": 0.0410, "flag_aprobada": 1, "flag_activada_30d": 1},
    ]).to_csv("data/inicial/fuente_evaluaciones_tdc.csv", index=False, encoding="utf-8-sig")

    # =========================================================================
    # CARGA INCREMENTAL (Lote nuevo para demostración en vivo y SCD Tipo 2)
    # =========================================================================
    pd.DataFrame([
        {"cedula_rif": "V-27472932", "saldo_promedio_pasivos_usd": 4800.00, "volumen_movimientos_mes_usd": 5300.00, "frecuencia_transacciones_mes": 50, "antiguedad_bdv_meses": 38},
        {"cedula_rif": "V-19445566", "saldo_promedio_pasivos_usd": 2100.00, "volumen_movimientos_mes_usd": 2900.00, "frecuencia_transacciones_mes": 34, "antiguedad_bdv_meses": 30},
    ]).to_csv("data/incremental/fuente_core_pasivos.csv", index=False, encoding="utf-8-sig")

    pd.DataFrame([
        {"cedula_rif": "V-27472932", "nombre_completo": "Eider Florian", "rango_etario": "26-35", "genero": "M", "segmento_ingresos": "Élite", "codigo_agencia": "AG-002", "score_crediticio_interno": 785, "categoria_sudeban": "A", "historial_mora_12m": 0},
        {"cedula_rif": "V-19445566", "nombre_completo": "Ana Rodríguez", "rango_etario": "26-35", "genero": "F", "segmento_ingresos": "Alto",  "codigo_agencia": "AG-001", "score_crediticio_interno": 745, "categoria_sudeban": "A", "historial_mora_12m": 0},
    ]).to_csv("data/incremental/fuente_clientes_riesgo.csv", index=False, encoding="utf-8-sig")

    pd.DataFrame([
        {"id_evaluacion_nk": "EVAL-1006", "fecha_solicitud": "2026-11-23", "cedula_rif": "V-27472932", "codigo_producto": "VISA-PLAT", "codigo_canal": "APP-BDV", "codigo_agencia": "AG-002", "monto_cupo_solicitado_usd": 3500, "monto_cupo_aprobado_usd": 3500, "probabilidad_incumplimiento_pd": 0.0110, "flag_aprobada": 1, "flag_activada_30d": 1},
        {"id_evaluacion_nk": "EVAL-1007", "fecha_solicitud": "2026-11-23", "cedula_rif": "V-19445566", "codigo_producto": "MC-DOR",    "codigo_canal": "APP-BDV", "codigo_agencia": "AG-001", "monto_cupo_solicitado_usd": 1500, "monto_cupo_aprobado_usd": 1500, "probabilidad_incumplimiento_pd": 0.0190, "flag_aprobada": 1, "flag_activada_30d": 1},
    ]).to_csv("data/incremental/fuente_evaluaciones_tdc.csv", index=False, encoding="utf-8-sig")

    print("[OK] Archivos CSV generados correctamente en 'data/inicial/' y 'data/incremental/'.")

if __name__ == "__main__":
    crear_estructura_csv()