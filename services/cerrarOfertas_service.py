import os, requests
from dotenv import load_dotenv
from config.connSQL import get_connectionSQL
from utils.logger import configurar_logger    
from config.connSL import obtener_session_sap

load_dotenv()
requests.packages.urllib3.disable_warnings()

logger = configurar_logger()

def cerrar_ofertas():
    conn = None
    cursor = None

    procesados = 0
    errores = 0

    try:
        # 1. Conectar a la BD HANA
        conn = get_connectionSQL()
        cursor = conn.cursor()

        query = """
                Select * from openquery(SAPHANA,
                    'Select Distinct t0."DocEntry", t0."DocNum" as "Oferta", t0."DocDate" as "FechaOferta", T0."DocStatus", T0."CANCELED", t0."NumAtCard" as "OCOferta", t0."U_TipoDoc" as "TipoDocOF" 
                    , t3."DocEntry" as "IdOV", t3."DocNum" as "OrdenVenta", t3."DocDate", t3."CardCode" as "FechaOV", t3."CardName", t3."NumAtCard", t3."U_TipoDoc" as "TipoDocumento"
                    From "CLPRDMAKITA"."OQUT" T0
                    LEFT JOIN "CLPRDMAKITA"."QUT1" T1 on t1."DocEntry" = t0."DocEntry"
                    LEFT JOIN "CLPRDMAKITA"."RDR1" T2 on t2."BaseEntry" = t1."DocEntry"
                    LEFT JOIN "CLPRDMAKITA"."ORDR" T3 on t3."DocEntry" = t2."DocEntry"
                    WHERE (YEAR(t0."DocDate")*12 + MONTH(t0."DocDate")) <= (YEAR(LAST_DAY(ADD_MONTHS(current_date,-2)))*12 + MONTH(LAST_DAY(ADD_MONTHS(current_date, -2))))
                    and t0."DocStatus" = ''O''
                    and substring(t0."U_TipoDoc",1,5) NOT IN (''VENTA'',''ORDEN'', ''GARAN'',''SINIE'',''OT GA'')
                    Order by 2
                    '
                )
                """
        
        cursor.execute(query)
        ofertas_procesar = [row[0] for row in cursor.fetchall()]

        if not ofertas_procesar:
            return "No hay ofertas pendientes por procesar."

        # 2. Conectar al Service Layer (obtenemos el objeto session)
        sl_base = os.getenv("SL_BASE")
        session = obtener_session_sap() 

        for doc_entry in ofertas_procesar:
            logger.info(f"Procesando cierre para DocEntry: {doc_entry}")

            try:
                # 3. Petición POST para cerrar la oferta
                close_url = f"{sl_base}/Quotations({doc_entry})/Close"
                
                # Para acciones como /Close en Service Layer, se envía un POST con body vacío o {}
                close_response = session.post(close_url, json={}, timeout=60)

                if close_response.status_code in (200, 201, 204):
                    # update_sql = """
                    #     UPDATE SAP.dbo.CerrarOfertasSAP
                    #     SET ESTADO = 'PROCESADO', FechaProceso = GETDATE()
                    #     WHERE DOCENTRY = ?
                    #     """
                    # cursor.execute(update_sql, (doc_entry,))
                    # conn.commit()
                    
                    procesados += 1

                    logger.info(f"Oferta {doc_entry} cerrada exitosamente.")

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

                        update_sql = """
                            UPDATE SAP.dbo.CerrarOfertasSAP 
                            SET ESTADO = ? , FechaProceso = GETDATE()
                            WHERE DocEntry = ?
                            """
                        mensaje_db = mensaje_db[:1000]

                    cursor.execute(update_sql, (mensaje_db, doc_entry))
                    conn.commit()
                    errores += 1
                    
                    logger.error(
                        f"Error HTTP {close_response.status_code} en "
                        f"DocEntry {doc_entry}: {mensaje_error}"
                    )

            except Exception as e:
                mensaje_error = str(e)
                update_sql = """
                    UPDATE SAP.dbo.CerrarOfertasSAP
                    SET ESTADO = ? , FechaProceso = GETDATE() 
                    WHERE DocEntry = ?
                    """
                mensaje_db = f"EXCEPCION: Al procesar la Oferta con el DocEntry Numero {doc_entry}"

                cursor.execute(update_sql, (mensaje_db, doc_entry))  
                conn.commit()
                errores += 1

                logger.info(f"Excepción al procesar DocEntry {doc_entry}: {mensaje_error}")

        logger.info (f"Proceso finalizado. Éxitos: {procesados}, Errores: {errores}")
        return f"Proceso finalizado. Éxitos: {procesados}, Errores: {errores}"

    except Exception as e:
        logger.error(f"Error general en cerrar_ofertas: {str(e)}")

        raise

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
