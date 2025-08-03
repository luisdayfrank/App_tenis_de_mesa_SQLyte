import json
import pandas as pd
import sqlite3 # Importar sqlite3 para db_manager si es necesario para cargar_pronosticos

# --- Inicio: Definición de cargar_pronosticos (copiada/adaptada de db_manager.txt) ---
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
# --- Fin: Definición de cargar_pronosticos ---

# --- Configuración Detallada de Estadísticas ---
# 'internal_key_for_code': {
# 'display_name': 'Nombre para Mostrar en Tabla',
# 'json_key': 'clave_original_en_el_json_de_resumen_global',
# 'type': 'direct', 'special_calc', 'dict_subkey', 'categorical'
# 'logic': True (más alto es mejor), False (más bajo es mejor)
# 'sub_key': 'sub_clave_para_tipo_dict_subkey' (opcional)
# 'value_map': {'texto_cat1': 1, 'texto_cat2': 2} (opcional, para 'categorical')
# 'calc_func': nombre_de_funcion_para_special_calc (opcional)
# }

def calculate_avg_rango(value_list):
    if isinstance(value_list, list) and len(value_list) == 2 and all(isinstance(x, (int, float)) for x in value_list):
        return (value_list[0] + value_list[1]) / 2.0
    return None

STATS_CONFIG = {
    # ---- Parte 1 (Revisadas y Mantenidas) ----
    'porcentaje_victorias_general': {'display_name': '% Victorias General', 'json_key': 'porcentaje_victorias_general', 'type': 'direct', 'logic': True},
    'rating_promedio_inicio_torneo': {'display_name': 'Rating Prom. Inicio Torneo', 'json_key': 'rating_jugador_promedio_torneo_inicio', 'type': 'direct', 'logic': True},
    'avg_rango_rating': {'display_name': 'Rating Prom. (Rango)', 'json_key': 'rango_rating_jugador', 'type': 'special_calc', 'calc_func': calculate_avg_rango, 'logic': True},
    'cambio_rating_prom_partido': {'display_name': 'Cambio Rating Prom. / Partido', 'json_key': 'cambio_rating_promedio_por_partido', 'type': 'direct', 'logic': True},
    'cambio_rating_prom_derrota': {'display_name': 'Cambio Rating Prom. / Derrota', 'json_key': 'cambio_rating_promedio_por_derrota', 'type': 'direct', 'logic': False}, # Más alto (menos negativo) es mejor
    'porcentaje_sets_ganados': {'display_name': '% Sets Ganados', 'json_key': 'porcentaje_sets_ganados', 'type': 'direct', 'logic': True},
    'porcentaje_puntos_ganados': {'display_name': '% Puntos Ganados', 'json_key': 'porcentaje_puntos_ganados', 'type': 'direct', 'logic': True},
    'dif_rating_prom_jugador_vs_rival': {'display_name': 'Dif. Rating Prom. Jugador vs Rival', 'json_key': 'diferencia_rating_promedio_jugador_vs_rival', 'type': 'direct', 'logic': True},
    'pct_victorias_vs_mayor_rating': {'display_name': '% Victorias vs >Rating', 'json_key': 'porcentaje_victorias_vs_mayor_rating', 'type': 'direct', 'logic': True},
    'pct_derrotas_vs_menor_rating': {'display_name': '% Derrotas vs <Rating', 'json_key': 'porcentaje_derrotas_vs_menor_rating', 'type': 'direct', 'logic': False},
    'posicion_promedio_torneos': {'display_name': 'Posición Prom. Torneos', 'json_key': 'posicion_promedio_torneos', 'type': 'direct', 'logic': False},
    'porcentaje_torneos_ganados': {'display_name': '% Torneos Ganados', 'json_key': 'porcentaje_torneos_ganados', 'type': 'direct', 'logic': True},
    'volatilidad_delta': {'display_name': 'Volatilidad Delta', 'json_key': 'volatilidad_delta', 'type': 'direct', 'logic': False},
    'momentum_delta_ultimos_10': {'display_name': 'Momentum Delta Últimos 10', 'json_key': 'momentum_delta_acumulado_ultimos_10', 'type': 'direct', 'logic': True}, #True

    # ---- Nuevas Estadísticas para Parte 2 ----
    # Simples numéricas
    'total_partidos_jugados': {'display_name': 'Total Partidos Jugados', 'json_key': 'total_partidos_jugados', 'type': 'direct', 'logic': True},
    'total_victorias': {'display_name': 'Total Victorias', 'json_key': 'total_victorias', 'type': 'direct', 'logic': True},
    'total_derrotas': {'display_name': 'Total Derrotas', 'json_key': 'total_derrotas', 'type': 'direct', 'logic': False},
    'total_torneos_jugados': {'display_name': 'Total Torneos Jugados', 'json_key': 'total_torneos_jugados', 'type': 'direct', 'logic': True},
    'finales_jugadas': {'display_name': 'Finales Jugadas', 'json_key': 'finales_jugadas', 'type': 'direct', 'logic': True},
    'terceros_puestos_jugados': {'display_name': '3ros Puestos Jugados', 'json_key': 'terceros_puestos_jugados', 'type': 'direct', 'logic': True},
    'total_sets_ganados_jugador': {'display_name': 'Total Sets Ganados', 'json_key': 'total_sets_ganados_jugador', 'type': 'direct', 'logic': True},
    'total_sets_perdidos_jugador': {'display_name': 'Total Sets Perdidos', 'json_key': 'total_sets_perdidos_jugador', 'type': 'direct', 'logic': False}, #False
    'total_puntos_ganados_jugador': {'display_name': 'Total Puntos Ganados', 'json_key': 'total_puntos_ganados_jugador', 'type': 'direct', 'logic': True},
    'total_puntos_perdidos_jugador': {'display_name': 'Total Puntos Perdidos', 'json_key': 'total_puntos_perdidos_jugador', 'type': 'direct', 'logic': False},
    'victorias_vs_mayor_rating': {'display_name': 'Victorias vs >Rating (Abs)', 'json_key': 'victorias_vs_mayor_rating', 'type': 'direct', 'logic': True},
    'derrotas_vs_mayor_rating': {'display_name': 'Derrotas vs >Rating (Abs)', 'json_key': 'derrotas_vs_mayor_rating', 'type': 'direct', 'logic': False},
    'victorias_vs_menor_rating': {'display_name': 'Victorias vs <Rating (Abs)', 'json_key': 'victorias_vs_menor_rating', 'type': 'direct', 'logic': True},
    'derrotas_vs_menor_rating': {'display_name': 'Derrotas vs <Rating (Abs)', 'json_key': 'derrotas_vs_menor_rating', 'type': 'direct', 'logic': False},
    'torneos_ganados': {'display_name': 'Torneos Ganados (Abs)', 'json_key': 'torneos_ganados', 'type': 'direct', 'logic': True},
    'finales_ganadas': {'display_name': 'Finales Ganadas (Abs)', 'json_key': 'finales_ganadas', 'type': 'direct', 'logic': True},
    'finales_ganadas_pct': {'display_name': '% Finales Ganadas', 'json_key': 'finales_ganadas_pct', 'type': 'direct', 'logic': True},
    'terceros_puestos_ganados': {'display_name': '3ros Puestos Ganados (Abs)', 'json_key': 'terceros_puestos_ganados', 'type': 'direct', 'logic': True},
    'terceros_puestos_ganados_pct': {'display_name': '% 3ros Puestos Ganados', 'json_key': 'terceros_puestos_ganados_pct', 'type': 'direct', 'logic': True},

    # De diccionarios (sub-claves)
    'frec_vic_3_0': {'display_name': 'Frec: Victorias 3-0', 'json_key': 'frecuencia_marcadores', 'sub_key': 'victorias_3_0', 'type': 'dict_subkey', 'logic': True},
    'frec_derr_0_3': {'display_name': 'Frec: Derrotas 0-3', 'json_key': 'frecuencia_marcadores', 'sub_key': 'derrotas_0_3', 'type': 'dict_subkey', 'logic': False},
    
    'wr_vs_top': {'display_name': 'Winrate vs Rival Top', 'json_key': 'winrate_vs_categoria_rival', 'sub_key': 'winrate_vs_Top', 'type': 'dict_subkey', 'logic': True},
    'wr_vs_medio': {'display_name': 'Winrate vs Rival Medio', 'json_key': 'winrate_vs_categoria_rival', 'sub_key': 'winrate_vs_Medio', 'type': 'dict_subkey', 'logic': True},
    'wr_vs_bajo': {'display_name': 'Winrate vs Rival Bajo', 'json_key': 'winrate_vs_categoria_rival', 'sub_key': 'winrate_vs_Bajo', 'type': 'dict_subkey', 'logic': True},

    'ronda_final_wr': {'display_name': 'Winrate en Final (Ronda)', 'json_key': 'rendimiento_por_ronda', 'sub_key': ['final', 'win_rate'], 'type': 'dict_subkey', 'logic': True}, # sub_key anidado
    'ronda_gr_wr': {'display_name': 'Winrate en Grupos (Ronda)', 'json_key': 'rendimiento_por_ronda', 'sub_key': ['gr', 'win_rate'], 'type': 'dict_subkey', 'logic': True}, # sub_key anidado
    
    # Categórica
    'momentum_cat': {'display_name': 'Momentum Rating (Tendencia)', 'json_key': 'momentum_rating_ultimos_10_partidos', 'type': 'categorical', 
                     'value_map': {"Subida reciente de rating": 3, "Rating estable recientemente": 2, "Baja reciente de rating": 1, "No hay suficientes datos": 0, "No hay suficientes datos (menos de 10 o 2 partidos)":0 }, 
                     'logic': True}, # Después del mapeo, más alto es mejor
}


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
        else:
            return None
    except ValueError:
        return None

def get_stat_value(player_stats_dict, stat_config):
    """ Extrae el valor de una estadística según su configuración """
    json_key = stat_config['json_key']
    stat_type = stat_config['type']
    
    base_value = player_stats_dict.get(json_key)

    if base_value is None:
        return None

    if stat_type == 'direct':
        return base_value
    elif stat_type == 'special_calc':
        calc_func = stat_config.get('calc_func')
        return calc_func(base_value) if calc_func else None
    elif stat_type == 'dict_subkey':
        sub_key_config = stat_config['sub_key']
        current_val = base_value
        if isinstance(sub_key_config, list): # Para sub-claves anidadas
            for sk_part in sub_key_config:
                if isinstance(current_val, dict):
                    current_val = current_val.get(sk_part)
                else:
                    return None # No se puede seguir la ruta de sub_keys
            return current_val
        else: # Para sub-clave simple
             return base_value.get(sub_key_config) if isinstance(base_value, dict) else None
    elif stat_type == 'categorical':
        value_map = stat_config['value_map']
        return value_map.get(base_value) # Devuelve el valor numérico mapeado o None si la categoría no está en el mapa
    return None


def analizar_efectividad_resumen_global_v2(db_path=DB_NAME):
    pronosticos_tuplas = cargar_pronosticos(db_path)
    
    counters = {
        internal_key: {
            'acertado_superior_gano': 0, 'acertado_total': 0,
            'fallido_superior_gano': 0, 'fallido_total': 0,
            'general_superior_gano': 0, 'general_total': 0,
            'display_name': config['display_name']
        } for internal_key, config in STATS_CONFIG.items()
    }

    for p_tuple in pronosticos_tuplas:
        if len(p_tuple) != 21: continue

        pronostico_id = p_tuple[0]
        jugador1_nombre = p_tuple[2]
        jugador2_nombre = p_tuple[3]
        resumen_global_json_str = p_tuple[8]
        resultado_pronostico_manual = p_tuple[18]
        sets_partido_real = p_tuple[19]

        if not all([jugador1_nombre, jugador2_nombre, resumen_global_json_str, 
                    resultado_pronostico_manual in ["Acertado", "Fallido"],
                    sets_partido_real]):
            continue

        try:
            resumen_data_dict = json.loads(resumen_global_json_str)
        except json.JSONDecodeError: continue

        stats_j1_main_dict = resumen_data_dict.get(jugador1_nombre)
        stats_j2_main_dict = resumen_data_dict.get(jugador2_nombre)

        if not stats_j1_main_dict or not stats_j2_main_dict: continue
            
        ganador_real = determinar_ganador_real(sets_partido_real, jugador1_nombre, jugador2_nombre)
        if not ganador_real: continue

        for internal_key, config in STATS_CONFIG.items():
            val_j1 = get_stat_value(stats_j1_main_dict, config)
            val_j2 = get_stat_value(stats_j2_main_dict, config)

            if val_j1 is None or val_j2 is None or pd.isna(val_j1) or pd.isna(val_j2):
                continue 

            try:
                num_val_j1 = float(val_j1)
                num_val_j2 = float(val_j2)
            except (ValueError, TypeError): continue

            # Incrementar totales para esta estadística y categoría de pronóstico
            if resultado_pronostico_manual == "Acertado":
                counters[internal_key]['acertado_total'] += 1
            elif resultado_pronostico_manual == "Fallido":
                counters[internal_key]['fallido_total'] += 1
            counters[internal_key]['general_total'] += 1

            jugador_superior = None
            # La lógica True (más alto es mejor) se aplica después del mapeo para categóricas
            # y después del cálculo para especiales.
            # Para 'cambio_rating_promedio_por_derrota', más alto (menos negativo) es mejor.
            if config['json_key'] == 'cambio_rating_promedio_por_derrota':
                 if num_val_j1 > num_val_j2: jugador_superior = jugador1_nombre
                 elif num_val_j2 > num_val_j1: jugador_superior = jugador2_nombre
            elif config['logic']: # True: más alto es mejor
                if num_val_j1 > num_val_j2: jugador_superior = jugador1_nombre
                elif num_val_j2 > num_val_j1: jugador_superior = jugador2_nombre
            else: # False: más bajo es mejor
                if num_val_j1 < num_val_j2: jugador_superior = jugador1_nombre
                elif num_val_j2 < num_val_j1: jugador_superior = jugador2_nombre
            
            if jugador_superior and jugador_superior == ganador_real:
                if resultado_pronostico_manual == "Acertado":
                    counters[internal_key]['acertado_superior_gano'] += 1
                elif resultado_pronostico_manual == "Fallido":
                    counters[internal_key]['fallido_superior_gano'] += 1
                counters[internal_key]['general_superior_gano'] += 1
    
    results_list = []
    for internal_key, c in counters.items():
        pct_acertado = (c['acertado_superior_gano'] / c['acertado_total'] * 100) if c['acertado_total'] > 0 else 0
        pct_fallido = (c['fallido_superior_gano'] / c['fallido_total'] * 100) if c['fallido_total'] > 0 else 0
        pct_general = (c['general_superior_gano'] / c['general_total'] * 100) if c['general_total'] > 0 else 0
        results_list.append({
            "Estadística": c['display_name'],
            "Acertados (%)": round(pct_acertado, 2),
            "Fallidos (%)": round(pct_fallido, 2),
            "General (%)": round(pct_general, 2),
            "Muestra_Acertados": c['acertado_total'],
            "Muestra_Fallidos": c['fallido_total'],
            "Muestra_General": c['general_total']
        })
        
    return pd.DataFrame(results_list)


if __name__ == '__main__':
    print("Analizando efectividad de estadísticas del Resumen Global (Parte 2 - Expandido)...")
    
    df_resultados_analisis_v2 = analizar_efectividad_resumen_global_v2()
    
    if not df_resultados_analisis_v2.empty:
        print("\n=== Resultados del Análisis de Efectividad (Resumen Global - Parte 2) ===")
        pd.set_option('display.max_rows', None)
        pd.set_option('display.max_columns', None)
        pd.set_option('display.width', 1000)
        print(df_resultados_analisis_v2.sort_values(by="Estadística")) # Ordenar alfabéticamente para facilitar lectura
    else:
        print("No se generaron resultados. Verifica los siguientes puntos:")
        print(f"1. La base de datos '{DB_NAME}' existe y es accesible.")
        print("2. La tabla 'pronosticos' contiene datos.")
        print("3. Los pronósticos tienen 'resultado_registrado' como 'Acertado' o 'Fallido'.")
        print("4. Los pronósticos tienen 'sets_resultado' válidos (ej. '3:1').")
        print("5. El JSON 'resumen_global' está bien formado y contiene las claves de los jugadores y las estadísticas esperadas según STATS_CONFIG.")
