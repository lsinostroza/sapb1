from werkzeug.middleware.proxy_fix import ProxyFix
from flask import Flask, app, request, jsonify, g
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
import os, time, threading, sys
import jwt  
import datetime
from functools import lru_cache
from collections import OrderedDict

# Cargar variables de entorno
load_dotenv()

logger = configurar_logger()


def create_app ():

    app = Flask(__name__)
    api_name = "[API_SAPB1]"

    # Trust one proxy in front of us (adjust x_* if you chain more proxies)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    #CORS: adjust origins for producción
    CORS(app, resources={r"/api/*": {"origins": "*"}})

    @app.before_request
    def log_remote_ip():
        ip = request.headers.get('X-Forwarded-For', request.remote_addr)
        logger.info(f"{api_name} Request from IP: {ip} to {request.path}")

    @app.get('/health')
    def health():
        return jsonify(status='ok')

    def graceful_close_server():
        """Cerrar Waitress sin duplicar la lógica interna de shutdown."""
        server = app.config.get('waitress_server')
        if server:
            try:
                logger.info("Cerrando servidor Waitress (close sockets)...")
                server.close()  # dejar de aceptar nuevas conexiones
                # Importante: NO llamar server.wait(); waitress.run coordina el shutdown
            except Exception as e:
                logger.error(f"Error al cerrar servidor: {e}")

    @app.post('/admin/shutdown')
    def admin_shutdown():
        token = request.headers.get('X-Admin-Token')
        expected = os.getenv('ADMIN_TOKEN')
        if expected and token != expected:
            return jsonify(error='Unauthorized'), 401
        # Programar cierre para después de responder
        def _shutdown():
            # pequeña espera para permitir que la respuesta salga
            time.sleep(0.2)
            graceful_close_server()
        threading.Thread(target=_shutdown, daemon=True).start()
        return jsonify(message='Shutdown scheduled'), 202

    def restart_process():
        """Cerrar sockets y re-ejecutar el proceso."""
        graceful_close_server()
        python = sys.executable
        args = [python] + sys.argv
        logger.info("Reiniciando proceso...")
        os.execv(python, args)

    @app.post('/admin/restart')
    def admin_restart():
        token = request.headers.get('X-Admin-Token')
        expected = os.getenv('ADMIN_TOKEN')
        if expected and token != expected:
            return jsonify(error='Unauthorized'), 401
        threading.Thread(target=restart_process, daemon=True).start()
        return jsonify(message='Restart scheduled'), 202

    # Registrar blueprint
    app.register_blueprint(cerrar_entregas_bp, url_prefix="/api")
    app.register_blueprint(cerrar_ofertas_bp, url_prefix="/api")
    app.register_blueprint(cerrar_ov_sodimacimperial_bp, url_prefix="/api")
    app.register_blueprint(cerrar_ov_easyconstrumart_bp, url_prefix="/api")
    app.register_blueprint(cerrar_ordenventa_bp, url_prefix="/api")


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
    host = os.getenv("IP_SERVER") or '0.0.0.0'
    
    app = create_app()
    app.run(host=host, debug=debug, port=port)

    
    