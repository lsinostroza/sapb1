import os, requests
from dotenv import load_dotenv
from config.connSQL import get_connectionSQL
from utils.logger import configurar_logger    
from config.connSL import obtener_session_sap
from services.entregasProcesadas_service import insertar_entregas_procesadas

load_dotenv()
requests.packages.urllib3.disable_warnings()

logger = configurar_logger()

def cerrar_entregas():
    conn = None
    cursor = None

    procesados = 0
    errores = 0

    try:
        # 1. Conectar a la BD con datos HANA
        conn = get_connectionSQL()
        cursor = conn.cursor()

        query = """
            SELECT DocEntry
            FROM SAP.dbo.CerrarEntregasSAP
            WHERE ESTADO = 'PENDIENTE' 
            """
        
        cursor.execute(query)
        entregas_procesar = [row[0] for row in cursor.fetchall()]

        if not entregas_procesar:
            return "No hay entregas pendientes por procesar."

        # 2. Conectar al Service Layer (obtenemos el objeto session)
        sl_base = os.getenv("SL_BASE")
        session = obtener_session_sap() 

        for doc_entry in entregas_procesar:
            logger.info(f"Procesando cierre para DocEntry: {doc_entry}")

            try:
                # 3. Petición POST para cerrar la entrega
                close_url = f"{sl_base}/DeliveryNotes({doc_entry})/Close"
                
                # Para acciones como /Close en Service Layer, se envía un POST con body vacío o {}
                close_response = session.post(close_url, json={}, timeout=60)

                if close_response.status_code in (200, 201, 204):
                    update_sql = """
                        UPDATE SAP.dbo.CerrarEntregasSAP
                        SET ESTADO = 'PROCESADO', FechaProceso = GETDATE()
                        WHERE DOCENTRY = ?
                        """
                    cursor.execute(update_sql, (doc_entry,))
                    conn.commit()
                    procesados += 1

                    logger.info(f"Entrega {doc_entry} cerrada exitosamente.")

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
                            UPDATE SAP.dbo.CerrarEntregasSAP 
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
                    UPDATE SAP.dbo.CerrarEntregasSAP
                    SET ESTADO = ? , FechaProceso = GETDATE() 
                    WHERE DocEntry = ?
                    """
                mensaje_db = f"EXCEPCION: Al procesar la Entrega con el DocEntry Numero {doc_entry}"

                cursor.execute(update_sql, (mensaje_db, doc_entry))  
                conn.commit()
                errores += 1

                logger.info(f"Excepción al procesar DocEntry {doc_entry}: {mensaje_error}")


        #Llamada a función que inserta datos procesados en SAP B1
        insertar_entregas_procesadas()


        logger.info (f"Proceso finalizado. Éxitos: {procesados}, Errores: {errores}")
        return f"Proceso finalizado. Éxitos: {procesados}, Errores: {errores}"

    except Exception as e:
        logger.error(f"Error general en cerrar_entregas: {str(e)}")
        raise Exception(f"Error general en cerrar_entregas: {str(e)}")
        

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
