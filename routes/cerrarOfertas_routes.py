from flask import Blueprint, jsonify
from services.cerrarOfertas_service import cerrar_ofertas

cerrar_ofertas_bp = Blueprint('cerrar_ofertas_bp', __name__)

# Permitir GET y POST, y deshabilitar strict_slashes para evitar problemas con la "/" al final
@cerrar_ofertas_bp.route('/cerrarofertas', methods=['GET', 'POST'], strict_slashes=False)
def ejecutar_cierre_ofertas():
    try:
        result = cerrar_ofertas()

        return jsonify({
            "success": True,
            "message": result
        }), 200

    except Exception as e:
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500