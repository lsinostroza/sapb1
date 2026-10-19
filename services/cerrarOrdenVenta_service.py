import os, requests
from dotenv import load_dotenv
from config.conn import get_connection
from utils.logger import configurar_logger    
from config.connSL import obtener_session_sap

load_dotenv()
requests.packages.urllib3.disable_warnings()

logger = configurar_logger()

def cerrar_ordenesventa():
    conn = None
    cursor = None

    procesados = 0
    errores = 0

    try:
        # 1. Conectar a la BD HANA
        conn = get_connection()
        cursor = conn.cursor()
        
        query = """
                Select Distinct t0."DocEntry", t0."DocNum" as "OrdenVenta", t0."DocDate", t0."DocStatus", t0."CardCode", t4."CardFName", t0."U_TipoDoc"
                    , t3."DocNum", t3."DocDate", t3."FolioNum", t6."DocNum", t6."DocDate", t6."FolioNum"
                    From "CLPRDMAKITA"."ORDR" T0
                    LEFT JOIN "CLPRDMAKITA"."RDR1" T1 on t1."DocEntry" = t0."DocEntry"
                    LEFT JOIN "CLPRDMAKITA"."DLN1" T2 on t2."BaseEntry" = t1."DocEntry"
                    LEFT JOIN "CLPRDMAKITA"."ODLN" T3 on t3."DocEntry" = t2."DocEntry"
                    LEFT JOIN "CLPRDMAKITA"."OCRD" T4 on t4."CardCode" = t3."CardCode" 
                    LEFT JOIN "CLPRDMAKITA"."INV1" T5 on t5."BaseEntry" = t2."DocEntry"
                    LEFT JOIN "CLPRDMAKITA"."OINV" T6 on t6."DocEntry" = t5."DocEntry"
                    Where t3."CANCELED" = 'N' and t3."DocStatus" in ('O','C')
                    and t0."DocStatus" = 'O' and t0."CANCELED" = 'N' --and t0."U_TipoDoc" = 'VENTAS'
                    and t0."DocDate" < ADD_MONTHS(NEXT_DAY(LAST_DAY(current_date)),-3)  
                    and t4."GroupCode" <> 106 -- Grupo GS/CanalaModerno
                    Order by 3 desc
                """
        
        cursor.execute(query)
        ordenes_procesar = [row[0] for row in cursor.fetchall()]

        if not ordenes_procesar:
            return "No hay ordenes pendientes por procesar."
        # 2. Conectar al Service Layer (obtenemos el objeto session)
        sl_base = os.getenv("SL_BASE")
        session = obtener_session_sap() 

        for doc_entry in ordenes_procesar:
            logger.info(f"Procesando cierre para DocEntry: {doc_entry}")
            try:
                # 3. Petición POST para cerrar la orden
                close_url = f"{sl_base}/Orders({doc_entry})/Close"
                
                # Para acciones como /Close en Service Layer, se envía un POST con body vacío o {}
                close_response = session.post(close_url, json={}, timeout=60)
                if close_response.status_code in (200, 201, 204):
                    # update_sql = """
                    #     UPDATE SAP.dbo.CerrarOrdenesSAP
                    #     SET ESTADO = 'PROCESADO', FechaProceso = GETDATE()
                    #     WHERE DOCENTRY = ?
                    #     """
                    # cursor.execute(update_sql, (doc_entry,))
                    # conn.commit()
                    
                    procesados += 1
                    logger.info(f"Orden {doc_entry} cerrada exitosamente.")
                else:
                    try:
                        error_data = close_response.json()
                        error_info = error_data.get("error", {})
                        error_code = error_info.get("code", "")
                        message_info = error_info.get("message", {})
                        error_value = (
                            message_info.get("value", "")
                            if isinstance(message_info, dict)
                            else str(message_info)
                        )
                        mensaje_db = f"Codigo:{error_code} | {error_value}"
                    except Exception:
                        mensaje_db = f"ERROR_RESPONSE: {close_response.text}"
                    #     update_sql = """
                    #         UPDATE SAP.dbo.CerrarOrdenesSAP 
                    #         SET ESTADO = ? , FechaProceso = GETDATE()
                    #         WHERE DocEntry = ?
                    #         """
                    #     mensaje_db = mensaje_db[:1000]
                    # cursor.execute(update_sql, (mensaje_db, doc_entry))
                    # conn.commit()
                    errores += 1
                    
                    logger.error(
                        f"Error HTTP {close_response.status_code} en "
                        f"DocEntry {doc_entry}: {mensaje_error}"
                    )
            except Exception as e:
                mensaje_error = str(e)
                # update_sql = """
                #     UPDATE SAP.dbo.CerrarOrdenesSAP
                #     SET ESTADO = ? , FechaProceso = GETDATE() 
                #     WHERE DocEntry = ?
                #     """
                # mensaje_db = f"EXCEPCION: Al procesar la Orden con el DocEntry Numero {doc_entry}"
                # cursor.execute(update_sql, (mensaje_db, doc_entry))  
                # conn.commit()
                errores += 1
                logger.info(f"Excepción al procesar DocEntry {doc_entry}: {mensaje_error}")
        logger.info (f"Proceso finalizado. Éxitos: {procesados}, Errores: {errores}")
        return f"Proceso finalizado. Éxitos: {procesados}, Errores: {errores}"

    except Exception as e:
        logger.error(f"Error general en cerrar Ordenes de Venta: {str(e)}")
        raise

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

