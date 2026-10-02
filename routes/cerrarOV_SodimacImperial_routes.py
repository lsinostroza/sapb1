from flask import Blueprint, jsonify
from services.cerrarOrdenVenta_CM_SodimacImperial_service import cerrar_ordenventa_SodimacImperial

cerrar_ov_sodimacimperial_bp = Blueprint('cerrar_ov_sodimacimperial_bp', __name__)

# Permitir GET y POST, y deshabilitar strict_slashes para evitar problemas con la "/" al final
@cerrar_ov_sodimacimperial_bp.route('/cerrarordenventa-SodimacImperial', methods=['GET', 'POST'], strict_slashes=False)
def ejecutar_cierre_ordenventa():
    try:
        result = cerrar_ordenventa_SodimacImperial()

        return jsonify({
            "success": True,
            "message": result
        }), 200


    except Exception as e:
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500
