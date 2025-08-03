import json
import pandas as pd
import math
import sqlite3 # Para las funciones de base de datos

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
        else:
            return None
    except ValueError:
        return None
# --- Fin: Definición de cargar_pronosticos ---

# --- Configuración Detallada de Estadísticas de Killer Instinct ---
STATS_CONFIG_KI = {
    # Clave interna: {'display_name': 'Para Tabla', 'json_key': 'En JSON', 'type': 'direct', 'logic': True/False}
    'ki_std_rating': {'display_name': 'KI: Desv. Est. Rating', 'json_key': 'desviacion_estandar_rating_jugador', 'type': 'direct', 'logic': True},
    'ki_std_delta': {'display_name': 'KI: Desv. Est. Delta Partido', 'json_key': 'desviacion_estandar_delta_partido', 'type': 'direct', 'logic': True},
    'ki_racha_vic': {'display_name': 'KI: Racha Max Victorias', 'json_key': 'racha_victorias_mas_larga', 'type': 'direct', 'logic': True},
    'ki_racha_derr': {'display_name': 'KI: Racha Max Derrotas', 'json_key': 'racha_derrotas_mas_larga', 'type': 'direct', 'logic': False}, #False
    'ki_p5_jugados': {'display_name': 'KI: Partidos a 5 Sets Jugados', 'json_key': 'partidos_a_5_sets_jugados', 'type': 'direct', 'logic': True},
    'ki_p5_victorias': {'display_name': 'KI: Victorias en 5 Sets', 'json_key': 'victorias_en_5_sets', 'type': 'direct', 'logic': True},
    'ki_p5_derrotas': {'display_name': 'KI: Derrotas en 5 Sets', 'json_key': 'derrotas_en_5_sets', 'type': 'direct', 'logic': False}, #False
    'ki_p5_winrate': {'display_name': 'KI: Winrate en 5 Sets (%)', 'json_key': 'winrate_en_5_sets', 'type': 'direct', 'logic': True},
    'ki_pct_pts_set_decisivo': {'display_name': 'KI: Pts Ganados Set Decisivo (%)', 'json_key': 'porcentaje_puntos_ganados_sets_decisivos', 'type': 'direct', 'logic': True},
    'ki_prom_pts_set_decisivo': {'display_name': 'KI: Prom. Pts Jugador Set Decisivo', 'json_key': 'promedio_puntos_jugador_set_decisivo', 'type': 'direct', 'logic': True},
    'ki_sets_apretados_jugados': {'display_name': 'KI: Sets Apretados Jugados', 'json_key': 'sets_apretados_jugados', 'type': 'direct', 'logic': True},
    'ki_sets_apretados_ganados': {'display_name': 'KI: Sets Apretados Ganados', 'json_key': 'sets_apretados_ganados', 'type': 'direct', 'logic': True},
    'ki_pct_vic_sets_apretados': {'display_name': 'KI: Vic. Sets Apretados (%)', 'json_key': 'porcentaje_victorias_sets_apretados', 'type': 'direct', 'logic': True},
    'ki_remontadas_post_1er_set': {'display_name': 'KI: Remontadas (Tras Perder 1er Set)', 'json_key': 'partidos_remontados_tras_perder_1er_set', 'type': 'direct', 'logic': True},
    'ki_pct_remontadas_post_1er_set': {'display_name': 'KI: Remontadas (Tras Perder 1er Set) (%)', 'json_key': 'porcentaje_remontadas_tras_perder_1er_set', 'type': 'direct', 'logic': True},
    'ki_perdidos_post_ganar_1er_set': {'display_name': 'KI: Perdidos (Tras Ganar 1er Set)', 'json_key': 'partidos_perdidos_tras_ganar_1er_set', 'type': 'direct', 'logic': False},
    'ki_pct_perdidos_post_ganar_1er_set': {'display_name': 'KI: Perdidos (Tras Ganar 1er Set) (%)', 'json_key': 'porcentaje_derrotas_tras_ganar_1er_set', 'type': 'direct', 'logic': False},
    'ki_prom_dif_pts_sets_ganados': {'display_name': 'KI: Prom. Dif. Pts Sets Ganados', 'json_key': 'promedio_diferencial_puntos_sets_ganados', 'type': 'direct', 'logic': True},
    'ki_prom_dif_pts_sets_perdidos': {'display_name': 'KI: Prom. Dif. Pts Sets Perdidos', 'json_key': 'promedio_diferencial_puntos_sets_perdidos', 'type': 'direct', 'logic': True}, # Más alto (menos negativo) es mejor
    'ki_pct_sets_gan_comodo': {'display_name': 'KI: Sets Ganados Cómodamente (%)', 'json_key': 'porcentaje_sets_ganados_comodamente', 'type': 'direct', 'logic': True},
    'ki_pct_sets_perd_estrep': {'display_name': 'KI: Sets Perdidos Estrepitosamente (%)', 'json_key': 'porcentaje_sets_perdidos_estrepitosamente', 'type': 'direct', 'logic': False},
    'ki_winrate_finales_orig': {'display_name': 'KI: Winrate Finales (Orig.) (%)', 'json_key': 'winrate_finales_original', 'type': 'direct', 'logic': True},
    'ki_finales_jugadas_orig': {'display_name': 'KI: Finales Jugadas (Orig.)', 'json_key': 'finales_jugadas_original', 'type': 'direct', 'logic': True},
    'ki_vic_rem_2_sets': {'display_name': 'KI: Vic. Remontando 2 Sets Abajo', 'json_key': 'victorias_remontando_2_sets_abajo_marcador', 'type': 'direct', 'logic': True},
    'ki_pct_vic_rem_2_sets': {'display_name': 'KI: Vic. Remontando 2 Sets Abajo (%)', 'json_key': 'porcentaje_partidos_remontando_2_sets_abajo', 'type': 'direct', 'logic': True},
    'ki_match_point_conv_proxy': {'display_name': 'KI: Match Point Conv. (Proxy) (%)', 'json_key': 'match_point_conversion_pct_proxy', 'type': 'direct', 'logic': True},
    'ki_tasa_conv_gr_final': {'display_name': 'KI: Tasa Conversión Grupo a Final (%)', 'json_key': 'tasa_conversion_grupo_a_final', 'type': 'direct', 'logic': False}, #True
}

def analizar_killer_instinct_effectiveness(db_path=DB_NAME):
    pronosticos_tuplas = cargar_pronosticos(db_path)
    
    counters = {
        internal_key: {
            'acertado_superior_gano': 0, 'acertado_total': 0,
            'fallido_superior_gano': 0, 'fallido_total': 0,
            'general_superior_gano': 0, 'general_total': 0,
            'display_name': config['display_name']
        } for internal_key, config in STATS_CONFIG_KI.items()
    }

    for p_tuple in pronosticos_tuplas:
        if len(p_tuple) != 21: continue

        pronostico_id = p_tuple[0]
        jugador1_nombre = p_tuple[2]
        jugador2_nombre = p_tuple[3]
        killer_instinct_json_str = p_tuple[9] # Índice de killer_instinct
        resultado_manual = p_tuple[18]
        sets_reales = p_tuple[19]

        if not all([jugador1_nombre, jugador2_nombre, killer_instinct_json_str, 
                    resultado_manual in ["Acertado", "Fallido"],
                    sets_reales]):
            continue

        try:
            ki_data_dict = json.loads(killer_instinct_json_str)
        except json.JSONDecodeError: continue

        stats_j1_ki_dict = ki_data_dict.get(jugador1_nombre)
        stats_j2_ki_dict = ki_data_dict.get(jugador2_nombre)

        if not stats_j1_ki_dict or not stats_j2_ki_dict: continue
            
        ganador_real = determinar_ganador_real(sets_reales, jugador1_nombre, jugador2_nombre)
        if not ganador_real: continue

        for internal_key, config in STATS_CONFIG_KI.items():
            json_stat_key = config['json_key'] # La clave real en el JSON de KI

            val_j1 = stats_j1_ki_dict.get(json_stat_key)
            val_j2 = stats_j2_ki_dict.get(json_stat_key)

            if val_j1 is None or val_j2 is None or pd.isna(val_j1) or pd.isna(val_j2):
                continue 

            try:
                num_val_j1 = float(val_j1)
                num_val_j2 = float(val_j2)
            except (ValueError, TypeError): continue
            
            if resultado_manual == "Acertado":
                counters[internal_key]['acertado_total'] += 1
            elif resultado_manual == "Fallido":
                counters[internal_key]['fallido_total'] += 1
            counters[internal_key]['general_total'] += 1

            jugador_superior = None
            # Lógica especial para 'promedio_diferencial_puntos_sets_perdidos'
            if json_stat_key == 'promedio_diferencial_puntos_sets_perdidos':
                 if num_val_j1 > num_val_j2: jugador_superior = jugador1_nombre # Más alto (menos negativo) es mejor
                 elif num_val_j2 > num_val_j1: jugador_superior = jugador2_nombre
            elif config['logic']: # True: más alto es mejor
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
            "Estadística (KI)": c['display_name'], # Columna renombrada
            "Acertados (%)": round(pct_acertado, 2),
            "Fallidos (%)": round(pct_fallido, 2),
            "General (%)": round(pct_general, 2),
            "Muestra_Acertados": c['acertado_total'],
            "Muestra_Fallidos": c['fallido_total'],
            "Muestra_General": c['general_total']
        })
        
    return pd.DataFrame(results_list)


if __name__ == '__main__':
    print("Analizando efectividad de estadísticas de Killer Instinct...")
    
    df_resultados_ki = analizar_killer_instinct_effectiveness()
    
    if not df_resultados_ki.empty:
        print("\n=== Resultados del Análisis de Efectividad (Killer Instinct) ===")
        pd.set_option('display.max_rows', None)
        pd.set_option('display.max_columns', None)
        pd.set_option('display.width', 1000) # Ajustar ancho para tabla más ancha si es necesario
        print(df_resultados_ki.sort_values(by="Estadística (KI)"))
    else:
        print("No se generaron resultados para el análisis de Killer Instinct.")
        print("Verifica los siguientes puntos:")
        print(f"1. La base de datos '{DB_NAME}' existe y es accesible.")
        print("2. La tabla 'pronosticos' contiene datos.")
        print("3. La columna 'killer_instinct' en 'pronosticos' tiene el JSON esperado.")
        print("4. Los pronósticos tienen 'resultado_registrado' como 'Acertado' o 'Fallido'.")
        print("5. Los pronósticos tienen 'sets_resultado' válidos (ej. '3:1').")
