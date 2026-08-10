import os
import requests
from dotenv import load_dotenv
from config.conn import get_connection
from utils.logger import configurar_logger    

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
    sl_company = os.getenv("HANA_DATA")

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
            SELECT "DOCENTRY"
            FROM "CLPRDMAKITA"."MCL_CERRARENTREGAS"
            WHERE "ESTADO" = 'PENDIENTE'
            """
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

                if close_response.status_code in (200, 204):
                    logger.info(f"Entrega {doc_entry} cerrada correctamente.")
                    
                    # Actualizar estado en la BD HANA si aplica
                    cursor.execute(
                        'UPDATE "CLPRDMAKITA"."MCL_CERRARENTREGAS" SET "ESTADO" = 'PROCESADO' WHERE "DOCENTRY" = {doc_entry})
                    

                    conn.commit()
                    procesados += 1
                else:
                    logger.error(f"Error al cerrar entrega {doc_entry}: {close_response.status_code} - {close_response.text}")
                    errores += 1

            except Exception as e:
                logger.error(f"Excepción al procesar DocEntry {doc_entry}: {str(e)}")
                errores += 1

        return f"Proceso finalizado. Éxitos: {procesados}, Errores: {errores}"

    except Exception as e:
        logger.error(f"Error general en cerrar_entregas: {str(e)}")
        raise
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()