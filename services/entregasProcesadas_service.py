#Inserta datos procesados en SAP B1
from asyncio.log import logger

import jsonify
from config.connSQL import get_connectionSQL


def insertar_entregas_procesadas():

    try:
        conn = get_connectionSQL()
        cursor = conn.cursor()

        insert_sql = """ EXEC SAP.dbo.SP_InsertarEntregasCerradas """

        cursor.execute(insert_sql)
        conn.commit()

        logger.info("Datos procesados insertados en MCL_CERRARENTREGAS correctamente.")

        return jsonify({
                    "success": True,
                    "message": f"Datos procesados insertados en MCL_CERRARENTREGAS correctamente"
                }), 200
        
            

    except Exception as e:
        logger.error(f"Error al insertar datos procesados en SAP B1: {str(e)}")
        return jsonify({
                    "success": False,
                    "message": f"Error al insertar datos procesados en SAP B1: {str(e)}"
                }), 500   

