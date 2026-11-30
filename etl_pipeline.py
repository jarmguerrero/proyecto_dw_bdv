import argparse
import os
import re
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "dw_bdv_tdc",
    "user": "postgres",
    "password": "admin"
}

def leer_csv_seguro(ruta_archivo: str) -> pd.DataFrame:
    if not os.path.exists(ruta_archivo):
        raise FileNotFoundError(f"No se encontró el archivo '{ruta_archivo}'. Ejecuta primero 'python generar_datos.py'.")
    # sep=None con engine='python' detecta automáticamente si Excel guardó con ',' o ';'
    df = pd.read_csv(ruta_archivo, sep=None, engine="python", encoding="utf-8-sig")
    df.columns = df.columns.str.strip()
    return df

def limpiar_cedula(val):
    if pd.isna(val):
        return None
    s = re.sub(r'[^VEJG0-9]', '', str(val).upper().strip())
    if re.match(r'^[VEJG]\d{6,9}$', s):
        return f"{s[0]}-{s[1:]}"
    return None

def clasificar_movilizacion(freq, vol):
    if freq >= 30 and vol >= 2500:
        return "Alto"
    elif freq >= 12 and vol >= 250:
        return "Medio"
    elif freq > 0:
        return "Bajo"
    return "Inactivo"

def calcular_cupo_sugerido(freq, vol, saldo, score):
    if freq < 12 or vol < 250 or score < 600:
        return 0.0
    if score >= 720:
        return round(min(vol * 0.65 + saldo * 0.40, 8000.0), 2)
    return round(min(vol * 0.35 + saldo * 0.20, 2000.0), 2)

def ejecutar_etl(modo: str):
    ruta = f"data/{modo}"
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    filas_extraidas = 0
    filas_insertadas = 0
    filas_actualizadas = 0

    try:
        # 1. EXTRACT -> STAGING
        df_core = leer_csv_seguro(f"{ruta}/fuente_core_pasivos.csv")
        df_cli  = leer_csv_seguro(f"{ruta}/fuente_clientes_riesgo.csv")
        df_eval = leer_csv_seguro(f"{ruta}/fuente_evaluaciones_tdc.csv")
        filas_extraidas = len(df_eval)

        cur.execute("TRUNCATE stg_bdv.stg_core_pasivos, stg_bdv.stg_clientes_riesgo, stg_bdv.stg_evaluaciones_tdc;")
        execute_values(cur, "INSERT INTO stg_bdv.stg_core_pasivos VALUES %s", df_core.where(pd.notnull(df_core), None).values.tolist())
        execute_values(cur, "INSERT INTO stg_bdv.stg_clientes_riesgo VALUES %s", df_cli.where(pd.notnull(df_cli), None).values.tolist())
        execute_values(cur, "INSERT INTO stg_bdv.stg_evaluaciones_tdc VALUES %s", df_eval.where(pd.notnull(df_eval), None).values.tolist())

        # 2. TRANSFORM & EDQM
        df_core["cedula_rif"] = df_core["cedula_rif"].apply(limpiar_cedula)
        df_cli["cedula_rif"]  = df_cli["cedula_rif"].apply(limpiar_cedula)
        df_eval["cedula_rif"] = df_eval["cedula_rif"].apply(limpiar_cedula)

        for col in ["saldo_promedio_pasivos_usd", "volumen_movimientos_mes_usd", "frecuencia_transacciones_mes", "antiguedad_bdv_meses"]:
            df_core[col] = pd.to_numeric(df_core[col], errors="coerce").fillna(0)

        df_core_agg = df_core.dropna(subset=["cedula_rif"]).groupby("cedula_rif", as_index=False).agg({
            "saldo_promedio_pasivos_usd": "mean",
            "volumen_movimientos_mes_usd": "sum",
            "frecuencia_transacciones_mes": "sum",
            "antiguedad_bdv_meses": "max"
        })

        df_clientes_full = pd.merge(df_cli.dropna(subset=["cedula_rif"]), df_core_agg, on="cedula_rif", how="left").fillna({
            "saldo_promedio_pasivos_usd": 0.0,
            "volumen_movimientos_mes_usd": 0.0,
            "frecuencia_transacciones_mes": 0,
            "antiguedad_bdv_meses": 0,
            "score_crediticio_interno": 0
        })

        # 3. LOAD DIM_CLIENTE (SCD TIPO 2)
        for _, r in df_clientes_full.iterrows():
            niv_mov = clasificar_movilizacion(r["frecuencia_transacciones_mes"], r["volumen_movimientos_mes_usd"])
            cur.execute("""
                SELECT sk_cliente, segmento_ingresos, nivel_movilizacion
                FROM dw_tdc.dim_cliente
                WHERE cedula_rif = %s AND es_registro_actual = TRUE
            """, (r["cedula_rif"],))
            actual = cur.fetchone()

            if actual is None:
                cur.execute("""
                    INSERT INTO dw_tdc.dim_cliente
                    (cedula_rif, nombre_completo, rango_etario, genero, segmento_ingresos, antiguedad_bdv_meses, saldo_promedio_pasivos_usd, nivel_movilizacion, fecha_inicio_vigencia)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,CURRENT_DATE)
                """, (r["cedula_rif"], str(r["nombre_completo"]).strip(), str(r["rango_etario"]).strip(), str(r["genero"]).strip()[:1],
                      str(r["segmento_ingresos"]).strip(), int(r["antiguedad_bdv_meses"]), float(r["saldo_promedio_pasivos_usd"]), niv_mov))
            elif actual[1] != str(r["segmento_ingresos"]).strip() or actual[2] != niv_mov:
                cur.execute("""
                    UPDATE dw_tdc.dim_cliente
                    SET fecha_fin_vigencia = CURRENT_DATE - INTERVAL '1 day', es_registro_actual = FALSE
                    WHERE sk_cliente = %s
                """, (actual[0],))
                cur.execute("""
                    INSERT INTO dw_tdc.dim_cliente
                    (cedula_rif, nombre_completo, rango_etario, genero, segmento_ingresos, antiguedad_bdv_meses, saldo_promedio_pasivos_usd, nivel_movilizacion, fecha_inicio_vigencia)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,CURRENT_DATE)
                """, (r["cedula_rif"], str(r["nombre_completo"]).strip(), str(r["rango_etario"]).strip(), str(r["genero"]).strip()[:1],
                      str(r["segmento_ingresos"]).strip(), int(r["antiguedad_bdv_meses"]), float(r["saldo_promedio_pasivos_usd"]), niv_mov))

        # 4. LOAD DIM_TIEMPO & FACT_ASIGNACION_TDC (Idempotente + Miembro Desconocido -1)
        df_hechos = pd.merge(df_eval, df_clientes_full, on="cedula_rif", how="left", suffixes=("", "_cli"))
        meses_es = {1:"Enero",2:"Febrero",3:"Marzo",4:"Abril",5:"Mayo",6:"Junio",7:"Julio",8:"Agosto",9:"Septiembre",10:"Octubre",11:"Noviembre",12:"Diciembre"}
        dias_es  = {0:"Lunes",1:"Martes",2:"Miércoles",3:"Jueves",4:"Viernes",5:"Sábado",6:"Domingo"}

        for _, row in df_hechos.iterrows():
            dt = pd.to_datetime(row["fecha_solicitud"], format="mixed", dayfirst=True, errors="coerce")
            if pd.isna(dt):
                sk_tiempo = -1
            else:
                sk_tiempo = int(dt.strftime("%Y%m%d"))
                cur.execute("""
                    INSERT INTO dw_tdc.dim_tiempo VALUES (%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (sk_tiempo) DO NOTHING
                """, (sk_tiempo, dt.date(), dt.year, (dt.month - 1)//3 + 1, dt.month, meses_es[dt.month], dias_es[dt.weekday()]))

            # Lookups con fallback a -1 (Miembro Desconocido)
            cur.execute("SELECT sk_cliente FROM dw_tdc.dim_cliente WHERE cedula_rif = %s AND es_registro_actual = TRUE", (row["cedula_rif"],))
            sk_cliente = (cur.fetchone() or [-1])[0]

            cod_prod = str(row["codigo_producto"]).strip() if pd.notna(row["codigo_producto"]) else ""
            cur.execute("SELECT sk_producto_tdc FROM dw_tdc.dim_producto_tdc WHERE codigo_producto = %s", (cod_prod,))
            sk_producto = (cur.fetchone() or [-1])[0]

            cod_canal = str(row["codigo_canal"]).strip() if pd.notna(row["codigo_canal"]) else ""
            cur.execute("SELECT sk_canal_origen FROM dw_tdc.dim_canal_origen WHERE codigo_canal = %s", (cod_canal,))
            sk_canal = (cur.fetchone() or [-1])[0]

            cod_ag = str(row["codigo_agencia"]).strip() if pd.notna(row["codigo_agencia"]) else ""
            cur.execute("SELECT sk_agencia_geo FROM dw_tdc.dim_agencia_geo WHERE codigo_agencia = %s", (cod_ag,))
            res_ag = cur.fetchone()
            if res_ag is None:
                sk_agencia = -1
                cur.execute("INSERT INTO stg_bdv.stg_errores_calidad (fuente, registro_nk, motivo) VALUES (%s,%s,%s)",
                            ("fuente_evaluaciones_tdc", str(row["id_evaluacion_nk"]).strip(), f"Agencia '{cod_ag}' mapeada a sk=-1"))
            else:
                sk_agencia = res_ag[0]

            cat_sud = str(row.get("categoria_sudeban")).strip() if pd.notna(row.get("categoria_sudeban")) else ""
            cur.execute("SELECT sk_perfil_riesgo FROM dw_tdc.dim_perfil_riesgo WHERE categoria_sudeban = %s", (cat_sud,))
            sk_riesgo = (cur.fetchone() or [-1])[0]

            cupo_sug = calcular_cupo_sugerido(
                float(row.get("frecuencia_transacciones_mes", 0) or 0),
                float(row.get("volumen_movimientos_mes_usd", 0) or 0),
                float(row.get("saldo_promedio_pasivos_usd", 0) or 0),
                float(row.get("score_crediticio_interno", 0) or 0)
            )

            id_eval = str(row["id_evaluacion_nk"]).strip()
            cur.execute("""
                SELECT 1 FROM dw_tdc.fact_asignacion_tdc
                WHERE id_evaluacion_nk = %s AND sk_tiempo_solicitud = %s
            """, (id_eval, sk_tiempo))
            ya_existe = cur.fetchone() is not None

            cur.execute("""
                INSERT INTO dw_tdc.fact_asignacion_tdc (
                    id_evaluacion_nk, sk_tiempo_solicitud, sk_cliente, sk_producto_tdc,
                    sk_canal_origen, sk_agencia_geo, sk_perfil_riesgo,
                    monto_cupo_solicitado_usd, monto_cupo_aprobado_usd, cupo_sugerido_dw_usd,
                    score_crediticio_interno, probabilidad_incumplimiento_pd, flag_aprobada, flag_activada_30d
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (id_evaluacion_nk, sk_tiempo_solicitud) DO UPDATE SET
                    monto_cupo_aprobado_usd = EXCLUDED.monto_cupo_aprobado_usd,
                    cupo_sugerido_dw_usd = EXCLUDED.cupo_sugerido_dw_usd,
                    flag_aprobada = EXCLUDED.flag_aprobada,
                    flag_activada_30d = EXCLUDED.flag_activada_30d;
            """, (
                id_eval, sk_tiempo, sk_cliente, sk_producto, sk_canal, sk_agencia, sk_riesgo,
                float(row["monto_cupo_solicitado_usd"]), float(row["monto_cupo_aprobado_usd"]), cupo_sug,
                int(float(row.get("score_crediticio_interno", 0) or 0)), float(row["probabilidad_incumplimiento_pd"]),
                int(row["flag_aprobada"]), int(row["flag_activada_30d"])
            ))
            if ya_existe:
                filas_actualizadas += 1
            else:
                filas_insertadas += 1

        cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY dw_tdc.cubo_colocacion_regional;")
        cur.execute("""
            INSERT INTO dw_tdc.log_cargas_etl (tipo_carga, filas_extraidas, filas_insertadas, filas_actualizadas, estado, detalle_mensaje)
            VALUES (%s, %s, %s, %s, 'EXITO', 'Carga completada y vista materializada refrescada')
        """, (modo.upper(), filas_extraidas, filas_insertadas, filas_actualizadas))
        conn.commit()
        print(f"[EXITO] Modo={modo.upper()} | Extraídas={filas_extraidas} | Insertadas={filas_insertadas} | Actualizadas={filas_actualizadas}")

    except Exception as e:
        conn.rollback()
        cur.execute("""
            INSERT INTO dw_tdc.log_cargas_etl (tipo_carga, filas_extraidas, filas_insertadas, filas_actualizadas, estado, detalle_mensaje)
            VALUES (%s, %s, 0, 0, 'ERROR', %s)
        """, (modo.upper(), filas_extraidas, str(e)))
        conn.commit()
        print(f"[ERROR] {e}")
    finally:
        cur.close()
        conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pipeline ETL - Data Warehouse TDC BDV")
    parser.add_argument("--modo", choices=["inicial", "incremental"], default="inicial", help="Lote a procesar")
    args = parser.parse_args()
    ejecutar_etl(args.modo)