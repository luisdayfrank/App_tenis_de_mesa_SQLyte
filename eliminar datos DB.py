import sqlite3

db_path = "data/historial_jugadores.db"  # Asegúrate de que la ruta sea correcta
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Obtener todas las tablas
cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
tables = cursor.fetchall()

# Eliminar los datos de cada tabla
for table in tables:
    table_name = table[0]
    cursor.execute(f"DELETE FROM {table_name};")

# Guardar los cambios y cerrar la transacción antes de ejecutar VACUUM
conn.commit()

# Ahora se puede ejecutar VACUUM sin problema
cursor.execute("VACUUM;")

# Cerrar conexión
conn.close()

print("Base de datos limpiada exitosamente.")
