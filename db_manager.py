import sqlite3
import pandas as pd
import os
import json
from datetime import datetime # Necesario para la fecha de guardado
from io import StringIO
DB_NAME = "data/historial_jugadores.db"

def init_db(db_name=DB_NAME):
    """
    Inicializa la base de datos, creando la tabla 'historial' si no existe.
    Añade la nueva columna 'nombre' si es necesario para compatibilidad con versiones anteriores.
    """
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    
    # Crear la tabla con la nueva columna 'nombre'
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS historial (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            jugador TEXT,
            nombre TEXT, -- NUEVA COLUMNA PARA EL NOMBRE COMPLETO
            fecha TEXT,
            hora_torneo TEXT,
            torneo TEXT,
            rating_jugador INTEGER,
            posicion TEXT,
            delta_total REAL,
            hora TEXT,
            ronda TEXT,
            rival TEXT,
            rating_rival INTEGER,
            resultado TEXT,
            sets TEXT,
            delta REAL,
            gano INTEGER  -- 0 for loss, 1 for win, NULL for undefined/error
        )
    ''')

    # Verificar y añadir la columna 'nombre' si no existe (para bases de datos antiguas)
    try:
        cursor.execute("PRAGMA table_info(historial)")
        columns = [info[1] for info in cursor.fetchall()]
        if 'nombre' not in columns:
            cursor.execute("ALTER TABLE historial ADD COLUMN nombre TEXT")
            print("Columna 'nombre' añadida a la tabla 'historial'.")
    except Exception as e:
        print(f"Error al verificar/añadir la columna 'nombre': {e}")


    # Crear índice para búsquedas rápidas y evitar duplicados
    cursor.execute('''
        CREATE INDEX IF NOT EXISTS idx_partido_unico
        ON historial (jugador, fecha, torneo, hora, rival, ronda)
    ''')
    conn.commit()
    conn.close()
    print(f"Database '{db_name}' inicializada.")

def actualizar_nombres_faltantes_sqlite(db_name=DB_NAME):
    """
    Busca jugadores que tengan algunos registros con 'nombre' y otros sin él,
    y actualiza los registros NULL con el nombre completo encontrado.
    Retorna el número de filas actualizadas.
    """
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    updated_rows = 0
    try:
        # 1. Encontrar todos los jugadores y sus nombres completos de las filas que SÍ lo tienen
        cursor.execute("SELECT DISTINCT jugador, nombre FROM historial WHERE nombre IS NOT NULL")
        jugadores_con_nombre = cursor.fetchall()

        if not jugadores_con_nombre:
            return 0

        # 2. Para cada jugador, actualizar las filas donde el nombre es NULL
        for jugador_abbr, nombre_completo in jugadores_con_nombre:
            cursor.execute("""
                UPDATE historial
                SET nombre = ?
                WHERE jugador = ? AND (nombre IS NULL OR nombre = '')
            """, (nombre_completo, jugador_abbr))
            
            if cursor.rowcount > 0:
                updated_rows += cursor.rowcount
        
        conn.commit()
        if updated_rows > 0:
            print(f"Se actualizaron los nombres completos para {updated_rows} registros antiguos.")

    except sqlite3.Error as e:
        print(f"Error al actualizar nombres faltantes: {e}")
    finally:
        conn.close()
    return updated_rows

def actualizar_historial_sin_duplicados_sqlite(nuevos_historiales_dict, db_name=DB_NAME):
    """
    Añade nuevos registros de partidos a la base de datos SQLite, evitando duplicados.
    'nuevos_historiales_dict' es un diccionario donde las claves son nombres de jugadores
    y los valores son listas de diccionarios de partidos.
    Ahora también maneja la nueva columna 'nombre'.
    """
    init_db(db_name)

    all_nuevos_partidos = []
    for jugador, partidos in nuevos_historiales_dict.items():
        for partido in partidos:
            partido_copy = partido.copy()
            # Si el 'jugador' no está en el diccionario del partido (caso de formato organizado), lo añadimos
            if 'jugador' not in partido_copy or pd.isna(partido_copy['jugador']):
                 partido_copy['jugador'] = jugador
            all_nuevos_partidos.append(partido_copy)

    if not all_nuevos_partidos:
        return 0, 0

    df_nuevos = pd.DataFrame(all_nuevos_partidos)
    if df_nuevos.empty:
        return 0, 0

    # Columnas esperadas del parser + la nueva columna 'nombre'
    expected_cols = [
        "fecha", "hora_torneo", "torneo", "rating_jugador", "posicion",
        "delta_total", "hora", "ronda", "rival", "rating_rival",
        "resultado", "sets", "delta", "jugador", "nombre" # <- 'nombre' añadido
    ]
    for col in expected_cols:
        if col not in df_nuevos.columns:
            df_nuevos[col] = None

    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    nuevos_agregados_count = 0
    duplicados_count = 0

    clave_unicidad = ['jugador', 'fecha', 'torneo', 'hora', 'rival', 'ronda']

    for _, row in df_nuevos.iterrows():
        conditions = []
        values = []
        for col_key in clave_unicidad:
            val = row.get(col_key)
            if pd.isna(val):
                conditions.append(f"{col_key} IS NULL")
            else:
                conditions.append(f"{col_key} = ?")
                values.append(val)

        query_check = f"SELECT id FROM historial WHERE {' AND '.join(conditions)}"
        cursor.execute(query_check, values)

        if cursor.fetchone():
            duplicados_count += 1
        else:
            row_dict = row.to_dict()
            if 'gano' not in row_dict or pd.isna(row_dict['gano']):
                 row_dict['gano'] = calcular_gano_sqlite(row_dict.get('resultado'))
            
            cursor.execute("PRAGMA table_info(historial)")
            table_columns = [info[1] for info in cursor.fetchall()]
            
            # Filtrar el diccionario para insertar solo columnas que existen en la tabla
            data_to_insert = {k: v for k, v in row_dict.items() if k in table_columns and k != 'id' and pd.notna(v)}

            if not data_to_insert:
                continue

            insert_cols = ', '.join(data_to_insert.keys())
            placeholders = ', '.join(['?'] * len(data_to_insert))
            insert_values = tuple(data_to_insert.values())

            try:
                cursor.execute(f"INSERT INTO historial ({insert_cols}) VALUES ({placeholders})", insert_values)
                nuevos_agregados_count += 1
            except sqlite3.Error as e_insert:
                print(f"Error insertando fila: {row_dict} \nError: {e_insert}")

    conn.commit()
    conn.close()

    # Devolvemos el conteo para que la UI pueda reportarlo
    return nuevos_agregados_count, duplicados_count
def migrate_excel_to_sqlite(excel_path="data/historial_general.xlsx", db_name=DB_NAME):
    """Migrates data from the existing Excel file to the SQLite database."""
    if not os.path.exists(excel_path):
        print(f"Excel file {excel_path} not found. Nothing to migrate.") # [cite: 5]
        return

    try:
        df_excel = pd.read_excel(excel_path)
    except Exception as e:
        print(f"Error reading Excel file {excel_path}: {e}")
        return

    if df_excel.empty:
        print(f"Excel file {excel_path} is empty. Nothing to migrate.")
        return

    # Ensure all expected columns exist, fill with None if not
    expected_cols = [ # [cite: 6]
        'jugador', 'fecha', 'hora_torneo', 'torneo', 'rating_jugador', # [cite: 6]
        'posicion', 'delta_total', 'hora', 'ronda', 'rival', 'rating_rival', # [cite: 6]
        'resultado', 'sets', 'delta', 'gano' # [cite: 6]
    ]
    for col in expected_cols:
        if col not in df_excel.columns:
            df_excel[col] = None 

    # Convert types if necessary, especially for 'gano' if it was Int64
    if 'gano' in df_excel.columns: # [cite: 7]
        df_excel['gano'] = pd.to_numeric(df_excel['gano'], errors='coerce').astype('Int64') # [cite: 7]


    conn = sqlite3.connect(db_name)
    try:
        df_excel.to_sql('historial', conn, if_exists='replace', index=False)
        print(f"Data from {excel_path} successfully migrated to {db_name}, table 'historial'.")
        arreglar_historial_sqlite(db_name) # [cite: 8]
    except Exception as e:
        print(f"Error migrating data to SQLite: {e}")
    finally:
        conn.close()

def cargar_historial_sqlite(db_name=DB_NAME):
    """Loads the entire match history from the SQLite database."""
    if not os.path.exists(db_name):
        init_db(db_name) 
        return pd.DataFrame() 

    conn = sqlite3.connect(db_name)
    try: # [cite: 9]
        df = pd.read_sql_query("SELECT * FROM historial", conn) # [cite: 9]
        return df # [cite: 9]
    except pd.io.sql.DatabaseError: 
        init_db(db_name)
        return pd.DataFrame()
    finally:
        conn.close()

def guardar_historial_df_sqlite(df, db_name=DB_NAME):
    """
    Saves a DataFrame to the 'historial' table in the SQLite database.
    This function will append new data. Duplicates should be handled before calling this [cite: 10]
    or by using actualizar_historial_sin_duplicados_sqlite. [cite: 11]
    """
    conn = sqlite3.connect(db_name)
    try:
        if 'id' in df.columns:
            df_to_save = df.drop(columns=['id'])
        else:
            df_to_save = df
        df_to_save.to_sql('historial', conn, if_exists='append', index=False)
        print(f"DataFrame appended to {db_name}, table 'historial'.") # [cite: 12]
    except Exception as e:
        print(f"Error saving DataFrame to SQLite: {e}")
    finally:
        conn.close()


def calcular_gano_sqlite(resultado_str):
    """Helper function to calculate 'gano' from a result string."""
    if pd.isna(resultado_str):
        return None
    try:
        res = str(resultado_str)
        if ':' in res:
            sets_ganados, sets_perdidos = map(int, res.split(':')) # [cite: 13]
            return 1 if sets_ganados > sets_perdidos else 0 # [cite: 13]
    except Exception:
        return None 
    return None 

def arreglar_historial_sqlite(db_name=DB_NAME):
    """
    Calculates or updates the 'gano' column in the SQLite 'historial' table
    for rows where it is NULL or needs recalculation. [cite: 14]
    """
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()

    try:
        cursor.execute("PRAGMA table_info(historial)")
        columns = [info[1] for info in cursor.fetchall()]
        if 'gano' not in columns:
            cursor.execute("ALTER TABLE historial ADD COLUMN gano INTEGER")
            conn.commit() # [cite: 15]
            print("Column 'gano' added to 'historial' table.")

        cursor.execute("SELECT id, resultado FROM historial WHERE gano IS NULL AND resultado IS NOT NULL")
        rows_to_update = cursor.fetchall()

        if not rows_to_update:
            print("Columna 'gano' ya está calculada para todas las filas aplicables o no hay resultados para procesar.") # [cite: 16]
            return

        updated_count = 0
        for row_id, resultado_str in rows_to_update:
            gano_value = calcular_gano_sqlite(resultado_str)
            if gano_value is not None:
                cursor.execute("UPDATE historial SET gano = ? WHERE id = ?", (gano_value, row_id)) # [cite: 17]
                updated_count += 1

        conn.commit()
        if updated_count > 0:
            print(f"Columna 'gano' actualizada para {updated_count} filas. (1 = ganó, 0 = perdió)")
        else:
            print("No se actualizaron filas para 'gano', podrían faltar resultados o estar en formato incorrecto.")

    except Exception as e: # [cite: 18]
        print(f"Error en arreglar_historial_sqlite: {e}") # [cite: 18]
    finally:
        conn.close()

def actualizar_historial_sin_duplicados_sqlite(nuevos_historiales_dict, db_name=DB_NAME):
    """
    Adds new match records to the SQLite database, avoiding duplicates. [cite: 19]
    'nuevos_historiales_dict' is a dictionary where keys are player names and values are lists of match dicts. [cite: 19]
    Returns the number of new records added and duplicates found. [cite: 20]
    """
    init_db(db_name) # [cite: 21]

    all_nuevos_partidos = []
    for jugador, partidos in nuevos_historiales_dict.items():
        for partido in partidos:
            partido_copy = partido.copy()
            partido_copy['jugador'] = jugador
            all_nuevos_partidos.append(partido_copy)

    if not all_nuevos_partidos:
        return 0, 0

    df_nuevos = pd.DataFrame(all_nuevos_partidos)
    if df_nuevos.empty: # [cite: 22]
        return 0, 0 # [cite: 22]

    expected_cols_from_parser = [ 
        "fecha", "hora_torneo", "torneo", "rating_jugador", "posicion",
        "delta_total", "hora", "ronda", "rival", "rating_rival",
        "resultado", "sets", "delta", "jugador"
    ]
    for col in expected_cols_from_parser:
        if col not in df_nuevos.columns: # [cite: 23]
            df_nuevos[col] = None # [cite: 23]

    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()
    nuevos_agregados_count = 0
    duplicados_count = 0

    clave_unicidad = ['jugador', 'fecha', 'torneo', 'hora', 'rival', 'ronda']

    for _, row in df_nuevos.iterrows():
        conditions = [] # [cite: 24]
        values = [] # [cite: 24]
        for col_key in clave_unicidad:
            val = row.get(col_key)
            if pd.isna(val): 
                conditions.append(f"{col_key} IS NULL")
            else:
                conditions.append(f"{col_key} = ?") # [cite: 25]
                values.append(val) # [cite: 25]

        query_check = f"SELECT id FROM historial WHERE {' AND '.join(conditions)}"
        cursor.execute(query_check, values)

        if cursor.fetchone():
            duplicados_count += 1
        else:
            row_dict = row.to_dict() # [cite: 26]
            if 'gano' not in row_dict or pd.isna(row_dict['gano']): 
                 row_dict['gano'] = calcular_gano_sqlite(row_dict.get('resultado'))

            cursor.execute("PRAGMA table_info(historial)") # [cite: 27]
            table_columns = [info[1] for info in cursor.fetchall()] # [cite: 27]
            data_to_insert = {k: row_dict[k] for k in table_columns if k in row_dict and k != 'id'}

            insert_cols = ', '.join(data_to_insert.keys())
            placeholders = ', '.join(['?'] * len(data_to_insert))
            insert_values = tuple(data_to_insert.values()) # [cite: 28]

            try:
                cursor.execute(f"INSERT INTO historial ({insert_cols}) VALUES ({placeholders})", insert_values)
                nuevos_agregados_count += 1
            except sqlite3.Error as e_insert:
                print(f"Error inserting row: {row_dict} \nError: {e_insert}")


    conn.commit()
    conn.close() # [cite: 29]

    if nuevos_agregados_count > 0:
        arreglar_historial_sqlite(db_name) 

    return nuevos_agregados_count, duplicados_count

def crear_tabla_pronosticos(conn):
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pronosticos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha_creacion TEXT DEFAULT CURRENT_TIMESTAMP,
            jugador1 TEXT NOT NULL,
            jugador2 TEXT NOT NULL,
            calificacion_j1 REAL,
            calificacion_j2 REAL,
            probabilidad_j1 REAL,
            probabilidad_j2 REAL,
            resumen_global TEXT,
            killer_instinct TEXT,
            rachas TEXT,
            torneos TEXT,
            h2h TEXT,
            common_opponents TEXT,
            ganador_pronosticado TEXT,
            odds_jugador1 REAL,
            odds_jugador2 REAL,
            overround REAL,
            -- Columnas para el resultado del pronóstico
            resultado_registrado TEXT,          -- "Acertado", "Fallido"
            sets_resultado TEXT,                -- "3:0", "2:3", etc.
            puntos_por_set_resultado TEXT     -- "11-8, 9-11, 11-5, 11-7"
        )
    ''')
    
    # Intentar añadir las columnas si no existen (para bases de datos existentes)
    # Columnas de la predicción
    cols_prediccion = [
        ("ganador_pronosticado", "TEXT"),
        ("odds_jugador1", "REAL"),
        ("odds_jugador2", "REAL"),
        ("overround", "REAL")
    ]
    # Columnas del resultado
    cols_resultado = [
        ("resultado_registrado", "TEXT"),
        ("sets_resultado", "TEXT"),
        ("puntos_por_set_resultado", "TEXT")
    ]

    existing_cols = [col[1] for col in cursor.execute("PRAGMA table_info(pronosticos)").fetchall()]

    for col_name, col_type in cols_prediccion + cols_resultado:
        if col_name not in existing_cols:
            try:
                cursor.execute(f"ALTER TABLE pronosticos ADD COLUMN {col_name} {col_type}")
                print(f"Columna '{col_name}' añadida a la tabla 'pronosticos'.")
            except sqlite3.OperationalError as e:
                # Esto puede pasar si la columna ya existe (aunque PRAGMA debería prevenirlo)
                # o si hay otro problema. Solo imprimir advertencia si no es "duplicate column".
                if "duplicate column name" not in str(e): # [cite: 34]
                     print(f"Advertencia al intentar añadir columna {col_name}: {e}") # [cite: 34]
    
    conn.commit()


def guardar_pronostico(db_path, pronostico_dict):
    conn = sqlite3.connect(db_path)
    crear_tabla_pronosticos(conn)  
    cursor = conn.cursor()

    resumen_global_json = json.dumps(pronostico_dict.get('resumen_global', {}))
    killer_instinct_json = json.dumps(pronostico_dict.get('killer_instinct', {}))
    rachas_json = json.dumps(pronostico_dict.get('rachas', {}))
    torneos_json = json.dumps(pronostico_dict.get('torneos', {}))
    h2h_json = json.dumps(pronostico_dict.get('h2h', {})) # [cite: 35]
    common_opponents_json = json.dumps(pronostico_dict.get('common_opponents', []))

    # Asegurarse de que todos los campos (incluidos los nuevos de resultado, que serán NULL al inicio) estén
    # considerados para la inserción si se van a añadir placeholders para ellos.
    # Por ahora, solo guardamos los datos de la predicción. Los campos de resultado se llenarán con UPDATE.
    cursor.execute('''
        INSERT INTO pronosticos (
            jugador1, jugador2, calificacion_j1, calificacion_j2,
            probabilidad_j1, probabilidad_j2, resumen_global, killer_instinct,
            rachas, torneos, h2h, common_opponents,
            ganador_pronosticado, odds_jugador1, odds_jugador2, overround
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', ( # [cite: 36]
        pronostico_dict['jugador1'],
        pronostico_dict['jugador2'],
        pronostico_dict.get('calificacion_j1'),
        pronostico_dict.get('calificacion_j2'),
        pronostico_dict.get('probabilidad_j1'),
        pronostico_dict.get('probabilidad_j2'),
        resumen_global_json,
        killer_instinct_json,
        rachas_json,
        torneos_json,
        h2h_json, # [cite: 37]
        common_opponents_json, # [cite: 37]
        pronostico_dict.get('ganador_pronosticado'), # [cite: 37]
        pronostico_dict.get('odds_jugador1'), # [cite: 37]
        pronostico_dict.get('odds_jugador2'), # [cite: 37]
        pronostico_dict.get('overround') # [cite: 37]
    ))
    conn.commit()
    conn.close()
    
def cargar_pronosticos(db_path):
    """
    Carga todos los pronósticos de la base de datos, seleccionando todas las columnas.
    Retorna una lista de tuplas.
    """
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        # Seleccionar TODAS las columnas para tener la información completa
        cursor.execute("SELECT * FROM pronosticos ORDER BY fecha_creacion DESC")
        pronosticos = cursor.fetchall()
        conn.close()
        return pronosticos
    except sqlite3.Error as e:
        print(f"Error al cargar pronósticos: {e}")
        return []

# --- NUEVAS FUNCIONES ---
def actualizar_resultado_pronostico(db_path, id_pronostico, resultado, sets, puntos_sets):
    """Actualiza el resultado de un pronóstico específico en la base de datos."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute('''
            UPDATE pronosticos
            SET resultado_registrado = ?,
                sets_resultado = ?,
                puntos_por_set_resultado = ?
            WHERE id = ?
        ''', (resultado, sets, puntos_sets, id_pronostico))
        conn.commit()
        print(f"Resultado del pronóstico ID {id_pronostico} actualizado.")
    except sqlite3.Error as e:
        print(f"Error al actualizar resultado del pronóstico ID {id_pronostico}: {e}")
    finally:
        conn.close()

def eliminar_pronostico_db(db_path, id_pronostico):
    """Elimina un pronóstico específico de la base de datos."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM pronosticos WHERE id = ?", (id_pronostico,))
        conn.commit()
        print(f"Pronóstico ID {id_pronostico} eliminado de la base de datos.")
    except sqlite3.Error as e:
        print(f"Error al eliminar pronóstico ID {id_pronostico}: {e}")
    finally:
        conn.close()

def crear_tabla_analisis_efectividad(conn):
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS analisis_efectividad_guardado (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha_analisis TEXT DEFAULT CURRENT_TIMESTAMP,
            pronosticos_usados_count INTEGER,
            overround_analysis_json TEXT,
            resumen_global_analysis_json TEXT,
            killer_instinct_analysis_json TEXT,
            torneos_analysis_json TEXT,
            oponentes_analysis_json TEXT
        )
    ''')
    conn.commit()

def guardar_resultados_analisis_efectividad(db_path, pronosticos_count, overround_df, resumen_df, ki_df, torneos_df, oponentes_df):
    conn = sqlite3.connect(db_path)
    crear_tabla_analisis_efectividad(conn) # Asegura que la tabla existe
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO analisis_efectividad_guardado (
                pronosticos_usados_count,
                overround_analysis_json,
                resumen_global_analysis_json,
                killer_instinct_analysis_json,
                torneos_analysis_json,
                oponentes_analysis_json,
                fecha_analisis 
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            pronosticos_count,
            overround_df.to_json(orient='records', indent=4) if overround_df is not None and not overround_df.empty else None,
            resumen_df.to_json(orient='records', indent=4) if resumen_df is not None and not resumen_df.empty else None,
            ki_df.to_json(orient='records', indent=4) if ki_df is not None and not ki_df.empty else None,
            torneos_df.to_json(orient='records', indent=4) if torneos_df is not None and not torneos_df.empty else None,
            oponentes_df.to_json(orient='records', indent=4) if oponentes_df is not None and not oponentes_df.empty else None,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        conn.commit()
        print("Resultados del análisis de efectividad guardados correctamente.")
        return cursor.lastrowid
    except sqlite3.Error as e:
        print(f"Error al guardar resultados del análisis de efectividad: {e}")
        return None
    finally:
        conn.close()

def cargar_ultimos_analisis_guardados(db_path, limit=1):
    """
    Carga el análisis más reciente guardado desde la base de datos.
    Devuelve un diccionario que contiene un DataFrame por cada módulo de análisis,
    o un diccionario vacío si no hay datos.
    """
    conn = None
    try:
        conn = sqlite3.connect(db_path)
        df_raw = pd.read_sql_query(f"SELECT * FROM analisis_efectividad_guardado ORDER BY fecha_analisis DESC LIMIT 1", conn)

        if df_raw.empty:
            print("INFO: No se encontraron registros en 'analisis_efectividad_guardado'.")
            return {}

        registro_reciente = df_raw.iloc[0]
        resultados_dfs = {}
        json_cols_map = {
            'overround_analysis_json': 'overround',
            'resumen_global_analysis_json': 'resumen_global',
            'killer_instinct_analysis_json': 'killer_instinct',
            'torneos_analysis_json': 'torneos',
            'oponentes_analysis_json': 'oponentes'
        }

        for json_col, df_key in json_cols_map.items():
            json_string = registro_reciente.get(json_col)
            if json_string and isinstance(json_string, str) and json_string.strip():
                try:
                    # Usar StringIO para evitar la advertencia de Pandas
                    resultados_dfs[df_key] = pd.read_json(StringIO(json_string))
                except ValueError as e_json:
                    print(f"Advertencia: JSON malformado o vacío en la columna {json_col}. Error: {e_json}")
                    resultados_dfs[df_key] = pd.DataFrame()
            else:
                resultados_dfs[df_key] = pd.DataFrame()

        resultados_dfs['pronosticos_usados_count'] = registro_reciente.get('pronosticos_usados_count')
        resultados_dfs['fecha_analisis'] = registro_reciente.get('fecha_analisis')

        return resultados_dfs
        
    except sqlite3.Error as e_sql:
        print(f"Error de SQLite al cargar últimos análisis: {e_sql}")
        return {}
    except Exception as e:
        print(f"Error general al cargar últimos análisis: {e}")
        return {}
    finally:
        if conn:
            conn.close()

# --- FIN DE NUEVAS FUNCIONES ---

if __name__ == "__main__":
    init_db() # [cite: 39]

    # 2. (Optional) Migrate data from your old Excel file to the new SQLite DB
    # This should typically be run only ONCE, or if you need to re-migrate.
    # Ensure 'data/historial_general.xlsx' exists or change the path.
#     migrate_excel_to_sqlite(excel_path="data/historial_general.xlsx")
# 
#     # Test cargar_historial_sqlite
#     df_historial = cargar_historial_sqlite()
#     print("\nHistorial cargado desde SQLite:")
#     print(df_historial.head())
# 
#     # Test arreglar_historial_sqlite
#     print("\nArreglando historial en SQLite...")
#     arreglar_historial_sqlite()
#     df_historial_arreglado = cargar_historial_sqlite()
#     print(df_historial_arreglado[['resultado', 'gano']].tail())

    # Test actualizar_historial_sin_duplicados_sqlite
    # sample_new_data = {
    #     "JugadorA": [
    #         {"fecha": "2024-05-23", "hora_torneo": "10:00", "torneo": "Test Open", "rating_jugador": 1500,
    #          "posicion": "1st", "delta_total": 10.5, "hora": "10:15", "ronda": "R1", "rival": "RivalX",
    #          "rating_rival": 1450, "resultado": "2:0", "sets": "6-3 6-4", "delta": 5.0},
    #         {"fecha": "2024-05-23", "hora_torneo": "10:00", "torneo": "Test Open", "rating_jugador": 1500,
    #          "posicion": "1st", "delta_total": 10.5, "hora": "11:30", "ronda": "R2", "rival": "RivalY",
    #          "rating_rival": 1550, "resultado": "1:2", "sets": "6-7 6-3 4-6", "delta": -4.0}
    #     ]
    # }
    # print("\nActualizando historial sin duplicados en SQLite...")
    # nuevos, duplicados = actualizar_historial_sin_duplicados_sqlite(sample_new_data)
    # print(f"Nuevos partidos agregados: {nuevos}, Duplicados encontrados: {duplicados}")
    # print(cargar_historial_sqlite().tail())
    pass
