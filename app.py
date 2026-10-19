from flask import Flask, request, jsonify, g
from flask_cors import CORS
from dotenv import load_dotenv
from routes.cerrarEntregas_routes import cerrar_entregas_bp 
from routes.cerrarOfertas_routes import cerrar_ofertas_bp
from routes.cerrarOV_SodimacImperial_routes import cerrar_ov_sodimacimperial_bp
from routes.cerrarOV_EasyConstrumart_routes import cerrar_ov_easyconstrumart_bp
from routes.cerrarOrdenVenta_routes import cerrar_ordenventa_bp
# from routes.ventas_route import ventas_bp
# from routes.numeroslpn_route import numeroslpn_bp
from utils.logger import configurar_logger
import os
import jwt  
import datetime
from functools import lru_cache
from collections import OrderedDict

# Cargar variables de entorno
load_dotenv()


# internal_api_key = os.getenv("API_KEY")


def create_app ():

    app = Flask(__name__)
    logger = configurar_logger()
    CORS(app) 

    # Registrar blueprint
    app.register_blueprint(cerrar_entregas_bp, url_prefix="/api")
    app.register_blueprint(cerrar_ofertas_bp, url_prefix="/api")
    app.register_blueprint(cerrar_ov_sodimacimperial_bp, url_prefix="/api")
    app.register_blueprint(cerrar_ov_easyconstrumart_bp, url_prefix="/api")
    app.register_blueprint(cerrar_ordenventa_bp, url_prefix="/api")
    
    # app.register_blueprint(ventas_bp, url_prefix="/api")
    # app.register_blueprint(totalventas_bp, url_prefix="/api")


    # @app.before_request
    # def validar_acceso_interno():

    #     if request.path == '/api/codesing':
    #         return None
            
    #     token = request.headers.get('X-API-KEY')
        
    #     try:
    #         # Validar token (puedes usar tu SECRET_KEY desde app.config)
    #         if not token or token != internal_api_key:
    #             logger.warning(f"Intento de acceso no autorizado desde IP: {request.remote_addr}")
    #             return jsonify({"error": "Acceso no autorizado: Token invalido o ausente"}), 401
            
    #     except Exception as e:
    #         return jsonify({"error": "Acceso no autorizado: Token invalido o expirado"}), 401
            
        
    @app.route('/')

    #def index():
    #    return jsonify({"status": "API Activa"})

    def home():
        logger.info("Ruta '/' accedida")
        return 'API SAPB1'

    # Manejo de errores
    @app.errorhandler(500)
    def error_500(e):
        logger.exception("Error 500")
        return jsonify(error="Error interno del servidor"), 500

    @app.errorhandler(404)
    def error_404(e):
        logger.warning("Ruta no encontrada")
        return jsonify(error="Ruta no encontrada"), 404

    return app    

if __name__ == '__main__':
    debug = os.getenv("APP_DEBUG", "False") == "True"
    port = int(os.getenv("APP_PORT", 5006))
    #app.run(host=os.getenv("IP_SERVER"), debug=debug, port=port)
    host = 'localhost' or '127.0.0.1'
    
    app = create_app()
    app.run(host=host, debug=debug, port=port)

    
    