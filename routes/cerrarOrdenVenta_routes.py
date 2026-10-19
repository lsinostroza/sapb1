from flask import Blueprint, jsonify
from services.cerrarOrdenVenta_service import cerrar_ordenesventa

cerrar_ordenventa_bp = Blueprint('cerrar_ordenventa_bp', __name__)

# Permitir GET y POST, y deshabilitar strict_slashes para evitar problemas con la "/" al final
@cerrar_ordenventa_bp.route('/cerrarordenventa', methods=['GET', 'POST'], strict_slashes=False)
def ejecutar_cierre_ordenventa():
    try:
        result = cerrar_ordenesventa()

        return jsonify({
            "success": True,
            "message": result
        }), 200


    except Exception as e:
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500
