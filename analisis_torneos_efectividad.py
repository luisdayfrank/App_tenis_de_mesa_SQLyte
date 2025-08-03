import json
import pandas as pd
import math
import sqlite3
from datetime import datetime

# --- Inicio: Definición de cargar_pronosticos y DB_NAME (como en scripts anteriores) ---
DB_NAME = "data/historial_jugadores.db"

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
            resultado_registrado TEXT,
            sets_resultado TEXT,
            puntos_por_set_resultado TEXT
        )
    ''')
    existing_cols = [col[1] for col in cursor.execute("PRAGMA table_info(pronosticos)").fetchall()]
    new_cols_to_check = [
        ("ganador_pronosticado", "TEXT"), ("odds_jugador1", "REAL"), ("odds_jugador2", "REAL"),
        ("overround", "REAL"), ("resultado_registrado", "TEXT"), ("sets_resultado", "TEXT"),
        ("puntos_por_set_resultado", "TEXT")
    ]
    for col_name, col_type in new_cols_to_check:
        if col_name not in existing_cols:
            try:
                cursor.execute(f"ALTER TABLE pronosticos ADD COLUMN {col_name} {col_type}")
            except sqlite3.OperationalError:
                pass
    conn.commit()

def cargar_pronosticos(db_path=DB_NAME):
    conn = sqlite3.connect(db_path)
    crear_tabla_pronosticos(conn)
    cursor = conn.cursor()
    cursor.execute('SELECT id, fecha_creacion, jugador1, jugador2, calificacion_j1, calificacion_j2, probabilidad_j1, probabilidad_j2, resumen_global, killer_instinct, rachas, torneos, h2h, common_opponents, ganador_pronosticado, odds_jugador1, odds_jugador2, overround, resultado_registrado, sets_resultado, puntos_por_set_resultado FROM pronosticos ORDER BY fecha_creacion DESC')
    pronosticos = cursor.fetchall()
    conn.close()
    return pronosticos

def determinar_ganador_real(sets_resultado_str, jugador1_nombre, jugador2_nombre):
    if not sets_resultado_str or ':' not in sets_resultado_str:
        return None
    try:
        parts = sets_resultado_str.split(':')
        sets_j1 = int(parts[0])
        sets_j2 = int(parts[1])
        if sets_j1 > sets_j2:
            return jugador1_nombre
        elif sets_j2 > sets_j1:
            return jugador2_nombre
    except ValueError: # Maneja el caso de sets vacíos o mal formateados
        return None
    return None # Por si acaso, aunque uno de los dos debería ganar
# --- Fin: Definición de cargar_pronosticos ---

# --- Funciones de Cálculo Específicas para Torneos ---
def parse_tournament_date(date_str):
    if not date_str or pd.isna(date_str):
        return None
    # Replica la lógica de tu stat_tournaments.txt para parsear fechas 
    date_str_cleaned = str(date_str).replace('Arp', 'Apr')
    try:
        return datetime.strptime(date_str_cleaned, '%d %b %Y')
    except ValueError:
        return None

def calculate_overall_avg_winrate(torneos_dict):
    if not torneos_dict or not isinstance(torneos_dict, dict):
        return None
    winrates = [stats['winrate'] for stats in torneos_dict.values() if isinstance(stats, dict) and 'winrate' in stats and stats['winrate'] is not None]
    return sum(winrates) / len(winrates) if winrates else None

def calculate_tournament_count(torneos_dict):
    if not torneos_dict or not isinstance(torneos_dict, dict):
        return 0 # O None si se prefiere
    return len(torneos_dict)

def calculate_total_tournament_matches(torneos_dict):
    if not torneos_dict or not isinstance(torneos_dict, dict):
        return 0 # O None
    total_matches = sum(stats.get('partidos', 0) for stats in torneos_dict.values() if isinstance(stats, dict))
    return total_matches

# --- Configuración Detallada de Estadísticas de Torneos ---
KEY_ROUNDS_TORNEOS = ["gr", "Final", "3rd"] # Rondas clave a analizar

STATS_CONFIG_TORNEOS = {
    'ut_posicion': {'display_name': 'Torneos: UT Posición', 'json_key': 'ultimo_torneo', 'sub_key': 'posicion', 'type': 'direct_numeric', 'logic': False},
    'ut_rating': {'display_name': 'Torneos: UT Rating', 'json_key': 'ultimo_torneo', 'sub_key': 'rating', 'type': 'direct_numeric', 'logic': True},
    'ut_recencia': {'display_name': 'Torneos: UT Recencia (Más reciente mejor)', 'json_key': 'ultimo_torneo', 'sub_key': 'fecha', 'type': 'special_date_comparison', 'logic': True},
}

for ronda_clave_t in KEY_ROUNDS_TORNEOS:
    STATS_CONFIG_TORNEOS[f'ronda_{ronda_clave_t.lower()}_wr'] = {
        'display_name': f'Torneos: WR Ronda "{ronda_clave_t}"', 'json_key': 'rondas', 'sub_key': [ronda_clave_t, 'winrate'], 'type': 'dict_subkey_numeric', 'logic': True
    }
    STATS_CONFIG_TORNEOS[f'ronda_{ronda_clave_t.lower()}_part'] = {
        'display_name': f'Torneos: Partidos Ronda "{ronda_clave_t}"', 'json_key': 'rondas', 'sub_key': [ronda_clave_t, 'partidos'], 'type': 'dict_subkey_numeric', 'logic': True
    }

STATS_CONFIG_TORNEOS.update({
    'overall_torneo_avg_wr': {'display_name': 'Torneos: Overall Avg Winrate', 'json_key': 'torneos', 'type': 'calc_avg_winrate', 'calc_func': calculate_overall_avg_winrate, 'logic': True},
    'overall_torneo_count': {'display_name': 'Torneos: Overall Count', 'json_key': 'torneos', 'type': 'calc_count', 'calc_func': calculate_tournament_count, 'logic': True},
    'overall_torneo_matches': {'display_name': 'Torneos: Overall Total Matches', 'json_key': 'torneos', 'type': 'calc_total_matches', 'calc_func': calculate_total_tournament_matches, 'logic': True},
})

def get_tournament_stat_value(player_data_dict, stat_config):
    """ Extrae o calcula el valor de una estadística de torneos """
    if not player_data_dict or not isinstance(player_data_dict, dict): return None # Asegurar que player_data_dict es un diccionario

    json_key = stat_config['json_key']
    stat_type = stat_config['type']
    
    # Obtener el diccionario base (ej. player_data_dict['ultimo_torneo'] o player_data_dict['rondas'])
    base_data_level = player_data_dict.get(json_key)
    if base_data_level is None and stat_type not in ['calc_avg_winrate', 'calc_count', 'calc_total_matches']: # Las funciones calc pueden manejar un dict vacío
        return None
    
    if stat_type == 'direct_numeric':
        if isinstance(base_data_level, dict):
            return base_data_level.get(stat_config['sub_key'])
        return None
    elif stat_type == 'special_date_comparison': # Para 'ut_recencia'
        if isinstance(base_data_level, dict):
            date_str = base_data_level.get(stat_config['sub_key'])
            return parse_tournament_date(date_str) # Devuelve objeto datetime o None
        return None
    elif stat_type == 'dict_subkey_numeric':
        if isinstance(base_data_level, dict):
            current_val = base_data_level
            sub_key_config = stat_config['sub_key']
            if isinstance(sub_key_config, list):
                for sk_part in sub_key_config:
                    if isinstance(current_val, dict):
                        current_val = current_val.get(sk_part)
                    else: return None
                return current_val
            else: # sub_key simple
                 return base_data_level.get(sub_key_config) if isinstance(base_data_level, dict) else None
        return None
    elif stat_type in ['calc_avg_winrate', 'calc_count', 'calc_total_matches']:
        calc_func = stat_config.get('calc_func')
        # Pasar el diccionario base (ej. player_data_dict['torneos']) a la función de cálculo
        return calc_func(base_data_level) if calc_func else None
    return None


def analizar_torneos_effectiveness(db_path=DB_NAME):
    pronosticos_tuplas = cargar_pronosticos(db_path)
    
    counters = {
        internal_key: {
            'acertado_superior_gano': 0, 'acertado_total': 0,
            'fallido_superior_gano': 0, 'fallido_total': 0,
            'general_superior_gano': 0, 'general_total': 0,
            'display_name': config['display_name']
        } for internal_key, config in STATS_CONFIG_TORNEOS.items()
    }

    for p_tuple in pronosticos_tuplas:
        if len(p_tuple) != 21: continue

        pronostico_id = p_tuple[0]
        jugador1_nombre = p_tuple[2]
        jugador2_nombre = p_tuple[3]
        torneos_json_str = p_tuple[11] # Índice de 'torneos' JSON
        resultado_manual = p_tuple[18]
        sets_reales = p_tuple[19]

        if not all([jugador1_nombre, jugador2_nombre, torneos_json_str, 
                    resultado_manual in ["Acertado", "Fallido"],
                    sets_reales]):
            continue

        try:
            torneos_data_dict_full = json.loads(torneos_json_str)
        except json.JSONDecodeError: continue

        # Obtener el diccionario de datos de torneo para cada jugador
        data_j1 = torneos_data_dict_full.get(jugador1_nombre)
        data_j2 = torneos_data_dict_full.get(jugador2_nombre)

        if not data_j1 or not data_j2: continue # Necesitamos datos para ambos jugadores
            
        ganador_real = determinar_ganador_real(sets_reales, jugador1_nombre, jugador2_nombre)
        if not ganador_real: continue

        for internal_key, config in STATS_CONFIG_TORNEOS.items():
            val_j1 = get_tournament_stat_value(data_j1, config)
            val_j2 = get_tournament_stat_value(data_j2, config)

            if val_j1 is None or val_j2 is None or pd.isna(val_j1) or pd.isna(val_j2):
                continue 

            # Para comparaciones numéricas directas y las calculadas que devuelven números
            if config['type'] != 'special_date_comparison':
                try:
                    num_val_j1 = float(val_j1)
                    num_val_j2 = float(val_j2)
                except (ValueError, TypeError): continue
            else: # Es una fecha (objeto datetime)
                num_val_j1 = val_j1 # Ya es datetime
                num_val_j2 = val_j2 # Ya es datetime
            
            if resultado_manual == "Acertado":
                counters[internal_key]['acertado_total'] += 1
            elif resultado_manual == "Fallido":
                counters[internal_key]['fallido_total'] += 1
            counters[internal_key]['general_total'] += 1

            jugador_superior = None
            if config['logic']: # True: más alto (o más reciente para fechas) es mejor
                if num_val_j1 > num_val_j2: jugador_superior = jugador1_nombre
                elif num_val_j2 > num_val_j1: jugador_superior = jugador2_nombre
            else: # False: más bajo es mejor
                if num_val_j1 < num_val_j2: jugador_superior = jugador1_nombre
                elif num_val_j2 < num_val_j1: jugador_superior = jugador2_nombre
            
            if jugador_superior and jugador_superior == ganador_real:
                if resultado_manual == "Acertado":
                    counters[internal_key]['acertado_superior_gano'] += 1
                elif resultado_manual == "Fallido":
                    counters[internal_key]['fallido_superior_gano'] += 1
                counters[internal_key]['general_superior_gano'] += 1
    
    results_list = []
    for internal_key, c in counters.items():
        pct_acertado = (c['acertado_superior_gano'] / c['acertado_total'] * 100) if c['acertado_total'] > 0 else 0
        pct_fallido = (c['fallido_superior_gano'] / c['fallido_total'] * 100) if c['fallido_total'] > 0 else 0
        pct_general = (c['general_superior_gano'] / c['general_total'] * 100) if c['general_total'] > 0 else 0
        results_list.append({
            "Estadística (Torneos)": c['display_name'],
            "Acertados (%)": round(pct_acertado, 2),
            "Fallidos (%)": round(pct_fallido, 2),
            "General (%)": round(pct_general, 2),
            "Muestra_Acertados": c['acertado_total'],
            "Muestra_Fallidos": c['fallido_total'],
            "Muestra_General": c['general_total']
        })
        
    return pd.DataFrame(results_list)


if __name__ == '__main__':
    print("Analizando efectividad de estadísticas de Torneos...")
    
    df_resultados_torneos = analizar_torneos_effectiveness()
    
    if not df_resultados_torneos.empty:
        print("\n=== Resultados del Análisis de Efectividad (Torneos) ===")
        pd.set_option('display.max_rows', None)
        pd.set_option('display.max_columns', None)
        pd.set_option('display.width', 1000)
        print(df_resultados_torneos.sort_values(by="Estadística (Torneos)"))
    else:
        print("No se generaron resultados para el análisis de Torneos.")
        print("Verifica los siguientes puntos:")
        print(f"1. La base de datos '{DB_NAME}' existe y es accesible.")
        print("2. La tabla 'pronosticos' contiene datos.")
        print("3. La columna 'torneos' en 'pronosticos' tiene el JSON esperado.")
        print("4. Los pronósticos tienen 'resultado_registrado' como 'Acertado' o 'Fallido'.")
        print("5. Los pronósticos tienen 'sets_resultado' válidos (ej. '3:1').")