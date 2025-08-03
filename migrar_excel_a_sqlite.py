import pandas as pd
from db_sqlite_manager import conectar_db, insertar_partidos

excel_path = "data/historial_general.xlsx"
df = pd.read_excel(excel_path)

conn = conectar_db()
insertar_partidos(df, conn)
conn.close()