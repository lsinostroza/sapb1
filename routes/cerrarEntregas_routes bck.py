from flask import Blueprint, jsonify
from services.cerrarEntregas_service import cerrar_entregas

cerrar_entregas_bp = Blueprint('cerrar_entregas_bp', __name__)

# Permitir GET y POST, y deshabilitar strict_slashes para evitar problemas con la "/" al final
@cerrar_entregas_bp.route('/cerrarentregas', methods=['GET', 'POST'], strict_slashes=False)
def ejecutar_cierre_entregas():
    try:
        result = cerrar_entregas()

        return jsonify({
            "success": True,
            "message": result
        }), 200

    except Exception as e:
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500