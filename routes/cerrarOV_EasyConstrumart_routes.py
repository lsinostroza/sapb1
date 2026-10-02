from flask import Blueprint, jsonify
from services.cerrarOrdenVenta_CM_EasyConstrumart_service import cerrar_ordenventa_EasyConstrumart

cerrar_ov_easyconstrumart_bp = Blueprint('cerrar_ov_easyconstrumart_bp', __name__)

# Permitir GET y POST, y deshabilitar strict_slashes para evitar problemas con la "/" al final
@cerrar_ov_easyconstrumart_bp.route('/cerrarordenventa-easyConstrumart', methods=['GET', 'POST'], strict_slashes=False)
def ejecutar_cerrar_ordenventa_EasyConstrumart():
    try:
        result = cerrar_ordenventa_EasyConstrumart()

        return jsonify({
            "success": True,
            "message": result
        }), 200
    
    except Exception as e:
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

    
