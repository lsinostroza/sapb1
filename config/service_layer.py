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

