import os, requests
from dotenv import load_dotenv
from config.conn import get_connection
from utils.logger import configurar_logger    
# from config.service_layer import conectar_service_layer

load_dotenv()
requests.packages.urllib3.disable_warnings()

logger = configurar_logger()

def conectar_service_layer():
    """
    Conecta al Service Layer de SAP B1 y retorna un objeto requests.Session activo.
    """
    sl_base = os.getenv("SL_BASE")  # Ej: https://endpoint-sl.sapenlanube.com:50000/b1s/v2
    sl_user = os.getenv("SL_USER")
    sl_pass = os.getenv("SL_PASS")
    sl_company = os.getenv("SL_COMPANY")

    login_url = f"{sl_base}/Login"
    payload = {
        "CompanyDB": sl_company,
        "UserName": sl_user,
        "Password": sl_pass
    }

    # Creamos un objeto Session para preservar cookies (B1SESSION y ROUTEID)
    session = requests.Session()
    session.verify = False  # Desactivar verificación de SSL global para la sesión

    response = session.post(login_url, json=payload, timeout=30)

    if response.status_code != 200:
        raise RuntimeError(f"Error al conectar al Service Layer: {response.text}")  

    logger.info("Conexión exitosa al Service Layer de SAP B1.")
    return session


def cerrar_entregas():
    conn = None
    cursor = None

    procesados = 0
    errores = 0

    try:
        # 1. Conectar a la BD HANA
        conn = get_connection()
        cursor = conn.cursor()

        query = """
            SELECT "FOLIOENTREGA"
            FROM "QAMAKITA"."MCL_TMP_ENTREGASCERRAR2"
            WHERE "ESTADO" = 'PENDIENTE'
            """
        # "MCL_CERRARENTREGAS"
        
        cursor.execute(query)
        entregas_procesar = [row[0] for row in cursor.fetchall()]

        if not entregas_procesar:
            return "No hay entregas pendientes por procesar."

        # 2. Conectar al Service Layer (obtenemos el objeto session)
        sl_base = os.getenv("SL_BASE")
        session = conectar_service_layer()

        for doc_entry in entregas_procesar:
            logger.info(f"Procesando cierre para DocEntry: {doc_entry}")

            try:
                # 3. Petición POST para cerrar la entrega
                close_url = f"{sl_base}/DeliveryNotes({doc_entry})/Close"
                
                # Para acciones como /Close en Service Layer, se envía un POST con body vacío o {}
                close_response = session.post(close_url, json={}, timeout=60)

                if close_response.status_code in (200, 201, 204):
                    update_sql = """
                        UPDATE "QAMAKITA"."MCL_TMP_ENTREGASCERRAR2"
                        SET "ESTADO" = 'PROCESADO'
                        WHERE "DOCENTRY" = ?
                        """
                    cursor.execute(update_sql, (doc_entry,))
                    conn.commit()
                    procesados += 1
                    relogins_consecutivos_fallidos = 0

                    logger.info(f"Entrega {doc_entry} cerrada exitosamente.")

                else:

                    try:
                        error_data = close_response.json()
                        mensaje_error = (
                            error_data.get("error", {})
                            .get("message", {})
                            .get("value", close_response.text)
                        )
                    except Exception:
                        mensaje_error = close_response.text

                    update_sql = """
                        UPDATE "QAMAKITA"."MCL_TMP_ENTREGASCERRAR2" 
                        SET "ESTADO" = ?
                        WHERE "DOCENTRY" = ?
                        """
                    mensaje_db = f"ERROR: {mensaje_error[:180]}"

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
                    UPDATE "QAMAKITA"."MCL_TMP_ENTREGASCERRAR2"
                    SET "ESTADO" = ?
                    WHERE "DOCENTRY" = ?
                    """
                mensaje_db = f"EXCEPCION: {mensaje_error[:180]}"

                cursor.execute(update_sql, mensaje_db, doc_entry)  
                conn.commit()
                errores += 1

                logger.info(f"Excepción al procesar DocEntry {doc_entry}: {mensaje_error}")

        logger.info (f"Proceso finalizado. Éxitos: {procesados}, Errores: {errores}")
        return f"Proceso finalizado. Éxitos: {procesados}, Errores: {errores}"

    except Exception as e:
        logger.error(f"Error general en cerrar_entregas: {str(e)}")

        raise

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()