import os
import requests
from dotenv import load_dotenv
from config.conn import get_connection
from config.service_layer import sl_manager

load_dotenv()
requests.packages.urllib3.disable_warnings()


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

        # 2. Recorrer y cerrar cada entrega.
        # sl_manager.request() ya maneja internamente: obtener sesión
        # viva, reintentar una vez si caducó, y hacerlo de forma
        # thread-safe (con lock), para no pisarse con otros servicios
        # que usen el mismo sl_manager en paralelo.
        #
        # Si Service Layer rechaza el login repetidamente (p.ej. límite
        # de sesiones concurrentes de la licencia agotado), no tiene
        # sentido seguir flooding /Login por cada DocEntry: cortamos el
        # proceso completo y lo dejamos para el siguiente ciclo.
        relogins_consecutivos_fallidos = 0
        MAX_RELOGINS_FALLIDOS = 3

        for doc_entry in entregas_procesar:
            print(f"Procesando cierre para DocEntry: {doc_entry}")

            try:
                close_response = sl_manager.request(
                    "POST",
                    f"DeliveryNotes({doc_entry})/Close",
                    json={},
                    verify=False,
                    timeout=60
                )

                if close_response.status_code in (200, 201, 204):
                    update_sql = """
                        UPDATE "CLPRDMAKITA"."MCL_CERRARENTREGAS"
                        SET "ESTADO" = 'PROCESADO'
                        WHERE "DOCENTRY" = ?
                        """
                    cursor.execute(update_sql, (doc_entry,))
                    conn.commit()
                    procesados += 1
                    relogins_consecutivos_fallidos = 0
                    print(f"Entrega {doc_entry} cerrada exitosamente.")

                else:
                    try:
                        error_data = close_response.json()
                        mensaje_error = (
                            error_data.get("error", {})
                            .get("message", {})
                            .get("value", close_response.text)
                        )
                    except Exception:
                        mensaje_error = close_response.text

                    update_sql = """
                        UPDATE "CLPRDMAKITA"."MCL_CERRARENTREGAS"
                        SET "ESTADO" = ?
                        WHERE "DOCENTRY" = ?
                        """
                    mensaje_db = "ERROR"  # : {mensaje_error[:180]}
                    cursor.execute(update_sql, (mensaje_db, doc_entry))
                    conn.commit()
                    errores += 1
                    print(
                        f"Error HTTP {close_response.status_code} en "
                        f"DocEntry {doc_entry}: {mensaje_error}"
                    )

            except Exception as e:
                mensaje_error = str(e)
                update_sql = """
                    UPDATE "CLPRDMAKITA"."MCL_CERRARENTREGAS"
                    SET "ESTADO" = ?
                    WHERE "DOCENTRY" = ?
                    """
                cursor.execute(update_sql, ("EXCEPCION", doc_entry))  # : {mensaje_error[:180]}
                conn.commit()
                errores += 1
                print(f"Excepción al procesar DocEntry {doc_entry}: {mensaje_error}")

                # Si la excepción vino de un fallo de login (-304 u otro
                # error de autenticación), lo contamos como relogin fallido.
                if "autenticación SL" in mensaje_error or "-304" in mensaje_error:
                    relogins_consecutivos_fallidos += 1
                    if relogins_consecutivos_fallidos >= MAX_RELOGINS_FALLIDOS:
                        print(
                            "Se alcanzó el máximo de relogins fallidos "
                            f"consecutivos ({MAX_RELOGINS_FALLIDOS}). "
                            "Abortando el resto del lote para no seguir "
                            "flooding /Login. Se reintentará en el próximo ciclo."
                        )
                        break

        return f"Proceso finalizado. Exitosos: {procesados}, Con Error: {errores}"

    except Exception as e:
        print(f"Error general en el proceso de cierre: {e}")
        raise e

    finally:
        if cursor:
            try:
                cursor.close()
            except Exception:
                pass

        if conn:
            try:
                conn.close()
            except Exception:
                pass

