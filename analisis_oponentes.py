import json
import pandas as pd
import math
import sqlite3
from statistics import mean, StatisticsError # Para calcular promedios fácilmente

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
    except ValueError:
        return None
    return None
# --- Fin: Definición de cargar_pronosticos ---

# --- Funciones de Cálculo Específicas para Rivales y H2H ---
# H2H Stats
def get_h2h_val(h2h_data_dict, key_template, player_name_or_total):
    if not h2h_data_dict or not isinstance(h2h_data_dict, dict): return None
    if key_template == "total": return h2h_data_dict.get('total')
    return h2h_data_dict.get(key_template.format(player_name_or_total))

# Common Opponents Stats
def get_co_val(co_data_list, calculation_type, j1_name_co=None, j2_name_co=None): # j1_name_co y j2_name_co no se usan aquí pero podrían para otras func
    if not isinstance(co_data_list, list): return None

    if calculation_type == 'count':
        return len(co_data_list)
    
    if not co_data_list: # Si la lista está vacía, no se pueden calcular otras métricas
        if calculation_type in ['j1_avg_wr', 'j1_avg_wr_adv', 'j1_better_wr_count']: return None if calculation_type != 'j1_better_wr_count' else 0
        return None

    if calculation_type == 'j1_avg_wr':
        j1_wrs = [r.get('wr_j1') for r in co_data_list if r.get('wr_j1') is not None]
        try: return mean(j1_wrs) if j1_wrs else None
        except StatisticsError: return None

    if calculation_type == 'j1_avg_wr_adv':
        diffs = []
        for r_data in co_data_list:
            wr1 = r_data.get('wr_j1')
            wr2 = r_data.get('wr_j2')
            if wr1 is not None and wr2 is not None:
                diffs.append(wr1 - wr2)
        try: return mean(diffs) if diffs else None
        except StatisticsError: return None
        
    if calculation_type == 'j1_better_wr_count':
        count = 0
        for r_data in co_data_list:
            wr1 = r_data.get('wr_j1')
            wr2 = r_data.get('wr_j2')
            if wr1 is not None and wr2 is not None and wr1 > wr2:
                count += 1
        return count
    return None


# --- Configuración Detallada de Estadísticas de Rivales y H2H ---
STATS_CONFIG_RIVALIDAD = {
    # H2H
    'h2h_j1_wr_vs_j2': {'display_name': 'H2H: J1 Winrate vs J2', 'source': 'h2h', 'calc_type': 'h2h_j1_wr', 'logic': 'j1_vs_j2_direct_wr'},
    'h2h_total_matches': {'display_name': 'H2H: Total Partidos', 'source': 'h2h', 'calc_type': 'h2h_total_matches', 'logic': True}, # Más es mejor (robustez)
    # Rivales Comunes (CO)
    'co_count': {'display_name': 'CO: # Rivales Comunes', 'source': 'co', 'calc_type': 'count', 'logic': True}, # Más es mejor
    'co_j1_avg_wr_advantage': {'display_name': 'CO: J1 Avg WR Ventaja vs J2', 'source': 'co', 'calc_type': 'j1_avg_wr_adv', 'logic': 'j1_vs_j2_metric'}, # Positivo mejor para J1
    'co_j1_better_wr_count': {'display_name': 'CO: J1 Mejor WR (# Rivales)', 'source': 'co', 'calc_type': 'j1_better_wr_count', 'logic': 'j1_vs_j2_count'}, # J1 > (Total/2)
    'co_j1_avg_wr': {'display_name': 'CO: J1 Avg WR vs Comunes', 'source': 'co', 'calc_type': 'j1_avg_wr', 'logic': True}, # Más alto es mejor (rendimiento J1)
}


def analizar_rivalidad_effectiveness(db_path=DB_NAME):
    pronosticos_tuplas = cargar_pronosticos(db_path)
    
    counters = {
        internal_key: {
            'acertado_superior_gano': 0, 'acertado_total': 0,
            'fallido_superior_gano': 0, 'fallido_total': 0,
            'general_superior_gano': 0, 'general_total': 0,
            'display_name': config['display_name']
        } for internal_key, config in STATS_CONFIG_RIVALIDAD.items()
    }

    for p_tuple in pronosticos_tuplas:
        if len(p_tuple) != 21: continue

        pronostico_id = p_tuple[0]
        jugador1_nombre = p_tuple[2]
        jugador2_nombre = p_tuple[3]
        h2h_json_str = p_tuple[12]
        co_json_str = p_tuple[13]
        resultado_manual = p_tuple[18]
        sets_reales = p_tuple[19]

        if not all([jugador1_nombre, jugador2_nombre, 
                    resultado_manual in ["Acertado", "Fallido"], sets_reales]):
            continue
            
        ganador_real = determinar_ganador_real(sets_reales, jugador1_nombre, jugador2_nombre)
        if not ganador_real: continue

        h2h_data = {}
        if h2h_json_str:
            try: h2h_data = json.loads(h2h_json_str)
            except json.JSONDecodeError: h2h_data = {}

        co_data_list = []
        if co_json_str:
            try: co_data_list = json.loads(co_json_str)
            except json.JSONDecodeError: co_data_list = []


        for internal_key, config in STATS_CONFIG_RIVALIDAD.items():
            metric_value_j1 = None # Valor de la métrica (puede ser comparativa o individual de J1)
            # Las funciones get_co_val y get_h2h_val devuelven la métrica principal
            
            if config['source'] == 'h2h':
                if config['calc_type'] == 'h2h_j1_wr':
                    metric_value_j1 = get_h2h_val(h2h_data, 'wr_{}', jugador1_nombre)
                elif config['calc_type'] == 'h2h_total_matches':
                    metric_value_j1 = get_h2h_val(h2h_data, 'total', None)
            elif config['source'] == 'co':
                metric_value_j1 = get_co_val(co_data_list, config['calc_type'])

            if metric_value_j1 is None or pd.isna(metric_value_j1):
                continue
            
            try:
                num_metric_value_j1 = float(metric_value_j1)
            except (ValueError, TypeError): continue # Si no es convertible a float
            
            # Si llegamos aquí, la métrica es válida. Incrementar totales.
            if resultado_manual == "Acertado":
                counters[internal_key]['acertado_total'] += 1
            elif resultado_manual == "Fallido":
                counters[internal_key]['fallido_total'] += 1
            counters[internal_key]['general_total'] += 1

            # Determinar el jugador superior
            superior_player_for_metric = None
            
            if config['logic'] == 'j1_vs_j2_direct_wr':
                wr_j1 = metric_value_j1 # Ya es el WR de J1
                wr_j2 = get_h2h_val(h2h_data, 'wr_{}', jugador2_nombre)
                if wr_j1 is not None and wr_j2 is not None:
                    if float(wr_j1) > float(wr_j2): superior_player_for_metric = jugador1_nombre
                    elif float(wr_j2) > float(wr_j1): superior_player_for_metric = jugador2_nombre
            
            elif config['logic'] == 'j1_vs_j2_metric': # Ej. co_j1_avg_wr_advantage
                if num_metric_value_j1 > 0: superior_player_for_metric = jugador1_nombre
                elif num_metric_value_j1 < 0: superior_player_for_metric = jugador2_nombre # J2 es superior si la ventaja de J1 es negativa
            
            elif config['logic'] == 'j1_vs_j2_count': # Ej. co_j1_better_wr_count
                # Necesitamos el conteo para J2 también para una comparación justa
                j2_better_wr_count = 0
                if co_data_list:
                    for r_data in co_data_list:
                        wr1 = r_data.get('wr_j1')
                        wr2 = r_data.get('wr_j2')
                        if wr1 is not None and wr2 is not None and wr2 > wr1:
                            j2_better_wr_count += 1
                
                if num_metric_value_j1 > j2_better_wr_count: superior_player_for_metric = jugador1_nombre
                elif j2_better_wr_count > num_metric_value_j1: superior_player_for_metric = jugador2_nombre

            elif config['logic'] is True: # Más alto es mejor (para métricas de J1 o de robustez)
                # Para h2h_total_matches y co_count, "superior" es si es suficientemente grande.
                # Para co_j1_avg_wr, "superior" es si el avg_wr de J1 es alto (e.g. > 0.5)
                if internal_key == 'h2h_total_matches' and num_metric_value_j1 >= 3: # Umbral arbitrario de robustez
                    superior_player_for_metric = "ContextoFuerte" # No es J1 o J2, sino que la stat es robusta
                elif internal_key == 'co_count' and num_metric_value_j1 >= 2: # Umbral arbitrario
                    superior_player_for_metric = "ContextoFuerte"
                elif internal_key == 'co_j1_avg_wr' and num_metric_value_j1 > 0.5: # J1 tiene buen rendimiento
                    superior_player_for_metric = jugador1_nombre
                # Si no, no se considera superior a J1 basado en esta métrica individual de J1.

            # Solo contamos si el 'superior_player_for_metric' (que puede ser J1 o J2) ganó.
            if superior_player_for_metric == ganador_real:
                if resultado_manual == "Acertado":
                    counters[internal_key]['acertado_superior_gano'] += 1
                elif resultado_manual == "Fallido":
                    counters[internal_key]['fallido_superior_gano'] += 1
                counters[internal_key]['general_superior_gano'] += 1
            # Caso especial para métricas de "ContextoFuerte" donde no hay un jugador superior, sino una condición.
            # La definición de "superior_gano" aquí es más si la *condición* (ej. H2H robusto) se asoció con la victoria del ganador real.
            # Esto se desvía del paradigma anterior y puede ser confuso.
            # Vamos a mantenerlo simple: para 'h2h_total_matches' y 'co_count', si J1 > J2 para esa métrica.
            # Pero estas métricas son un valor único, no una por jugador.

            # REVISIÓN DE LÓGICA DE SUPERIORIDAD PARA MÉTRICAS DE MAGNITUD (no comparativas J1 vs J2 directas)
            # Para 'h2h_total_matches', 'co_count', 'co_j1_avg_wr':
            # Estas no comparan J1 vs J2 directamente. ¿Cómo se asigna 'superioridad'?
            # Podríamos decir: J1 es "superior" si su 'co_j1_avg_wr' > 0.5.
            # Para 'h2h_total_matches' y 'co_count', la "superioridad" es si el valor es "alto".
            # Esto es un poco vago.

            # Simplificación: Para estas métricas, vamos a definir "superior" como J1 si cumple una condición umbral.
            if superior_player_for_metric is None and config['logic'] is True : # Métricas de magnitud pro-J1
                is_j1_conditionally_superior = False
                if internal_key == 'h2h_total_matches' and num_metric_value_j1 >= 3: is_j1_conditionally_superior = True
                elif internal_key == 'co_count' and num_metric_value_j1 >= 1: is_j1_conditionally_superior = True # Al menos 1 común
                elif internal_key == 'co_j1_avg_wr' and num_metric_value_j1 > 0.5: is_j1_conditionally_superior = True
                
                if is_j1_conditionally_superior and jugador1_nombre == ganador_real:
                    if resultado_manual == "Acertado": counters[internal_key]['acertado_superior_gano'] += 1
                    elif resultado_manual == "Fallido": counters[internal_key]['fallido_superior_gano'] += 1
                    counters[internal_key]['general_superior_gano'] += 1
                # Si no se cumple la condición de superioridad para J1, no hacemos nada más para estos contadores.


    results_list = []
    for internal_key, c in counters.items():
        pct_acertado = (c['acertado_superior_gano'] / c['acertado_total'] * 100) if c['acertado_total'] > 0 else 0
        pct_fallido = (c['fallido_superior_gano'] / c['fallido_total'] * 100) if c['fallido_total'] > 0 else 0
        pct_general = (c['general_superior_gano'] / c['general_total'] * 100) if c['general_total'] > 0 else 0
        results_list.append({
            "Estadística (Riv/H2H)": c['display_name'],
            "Acertados (%)": round(pct_acertado, 2),
            "Fallidos (%)": round(pct_fallido, 2),
            "General (%)": round(pct_general, 2),
            "Muestra_Acertados": c['acertado_total'],
            "Muestra_Fallidos": c['fallido_total'],
            "Muestra_General": c['general_total']
        })
        
    return pd.DataFrame(results_list)

if __name__ == '__main__':
    print("Analizando efectividad de estadísticas de Rivalidad (H2H y Rivales Comunes)...")
    
    df_resultados_rivalidad = analizar_rivalidad_effectiveness()
    
    if not df_resultados_rivalidad.empty:
        print("\n=== Resultados del Análisis de Efectividad (Rivales y H2H) ===")
        pd.set_option('display.max_rows', None)
        pd.set_option('display.max_columns', None)
        pd.set_option('display.width', 1000)
        print(df_resultados_rivalidad.sort_values(by="Estadística (Riv/H2H)"))
    else:
        print("No se generaron resultados para el análisis de Rivalidad.")
        print("Verifica los siguientes puntos:")
        print(f"1. La base de datos '{DB_NAME}' existe y es accesible.")
        print("2. La tabla 'pronosticos' contiene datos.")
        print("3. Las columnas 'h2h' y 'common_opponents' tienen el JSON esperado (pueden ser '{}' o '[]' si no hay datos).")
        print("4. Los pronósticos tienen 'resultado_registrado' como 'Acertado' o 'Fallido'.")
        print("5. Los pronósticos tienen 'sets_resultado' válidos (ej. '3:1').")