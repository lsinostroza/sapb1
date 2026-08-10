import pandas as pd
from config.connSQL import get_connectionSQL

def importar_excel_a_sql(ruta_archivo_excel):
    df = leer_excel_a_dataframe(ruta_archivo_excel)
    insertar_datos_entrega(df)


def leer_excel_a_dataframe(ruta_archivo):
    df = pd.read_excel(ruta_archivo)
    return df


def insertar_datos_entrega(df_excel, tabla_destino='LPNCrossDocking', campo_clave='OrdenVenta'):
    conn = get_connectionSQL()
    cursor = conn.cursor()

    mapeo_columnas = {
        "DocEntry": "DocEntry",
        "NumEntrega": "NumEntrega",
        "OrdenVenta": "OrdenVenta",
        "CardCode": "CardCode",
        "CardName": "CardName",
        "NumAtCard": "NumAtCard",
        "TipoProducto": "TipoProducto",
        "ItemCode": "ItemCode",
        "Quantity": "CantidadOrigen",
        "Local": "Local",
        "Tienda": "Tienda",
        "SKU": "SKU",
        "CantidadFinal": "CantidadFinal",
        "Embalaje": "Embalaje",
        "NumLPN": "NumLPN",
        "Despacho": "CheckLPN",
        "EAN13": "EAN13"
    }

    columnas_presentes = [col for col in df_excel.columns if col in mapeo_columnas]
    if not columnas_presentes:
        raise Exception("El archivo no contiene ninguna columna válida para importar.")

    mapeo_usado = {col: mapeo_columnas[col] for col in columnas_presentes}
    df = df_excel[columnas_presentes].rename(columns=mapeo_usado)

    columnas_sql = list(mapeo_usado.values())
    placeholders = ','.join(['?'] * len(columnas_sql))
    columnas_sql_str = ','.join(columnas_sql)

    insert_query = f"INSERT INTO {tabla_destino} ({columnas_sql_str}) VALUES ({placeholders})"
    delete_query = f"DELETE FROM {tabla_destino} WHERE {campo_clave} = ?"

    try:
        ordenes_procesadas = set()
        registros_insertados = 0

        for _, row in df.iterrows():
            orden = row.get(campo_clave)
            if orden is None:
                continue

            if orden not in ordenes_procesadas:
                cursor.execute(delete_query, (orden,))
                ordenes_procesadas.add(orden)

            valores = [row.get(col, None) for col in columnas_sql]

            # Validación de tipos
            for i, col in enumerate(columnas_sql):
                valor = valores[i]

                if col in ['DocEntry', 'NumEntrega', 'Quantity', 'CantidadFinal']:
                    try:
                        valores[i] = int(valor) if pd.notna(valor) else None
                    except ValueError:
                        raise Exception(f"Valor no válido para int en columna '{col}': {valor}")

                elif col in ['OrdenVenta', 'NumAtCard', 'CardCode', 'CardName', 'TipoProducto',
                             'ItemCode', 'Local', 'Tienda', 'SKU', 'Embalaje',
                             'NumLPN', 'EAN13', 'CheckLPN']:
                    valores[i] = str(valor) if pd.notna(valor) else None

            cursor.execute(insert_query, tuple(valores))
            registros_insertados += 1

        conn.commit()
        return registros_insertados

    except Exception as e:
        conn.rollback()
        raise Exception(f"Error al insertar datos de entrega: {str(e)}")

    finally:
        cursor.close()
        conn.close()
