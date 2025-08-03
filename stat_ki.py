import pandas as pd
import numpy as np

# --- Funciones Auxiliares para Parsear Sets y Puntos (Replicadas para modularidad) ---
def parsear_resultado_partido(resultado_str):
    """
    Parsea el string de resultado (ej. "3:1") para obtener los sets ganados
    por el jugador y los sets perdidos.
    Retorna (sets_jugador, sets_rival) o (None, None) si el formato es incorrecto.
    """
    try:
        partes = str(resultado_str).split(':')
        sets_jugador = int(partes[0])
        sets_rival = int(partes[1])
        return sets_jugador, sets_rival
    except:
        return None, None

def calcular_puntos_partido(row):
    """
    Calcula los puntos ganados y perdidos por el jugador en un partido
    a partir de la columna 'sets' y 'resultado'.
    También extrae los puntos de cada set individualmente.
    """
    sets_str = row['sets']
    
    puntos_jugador_total = 0
    puntos_rival_total = 0
    
    puntos_por_set_jugador = []
    puntos_por_set_rival = []
    sets_ganados_detalle_jugador = 0
    sets_perdidos_detalle_jugador = 0 # Sets ganados por el rival

    if pd.isna(sets_str):
        return pd.Series([0, 0, [], [], 0, 0], 
                         index=['puntos_jugador_partido', 'puntos_rival_partido', 
                                'puntos_set_jugador_lista', 'puntos_set_rival_lista',
                                'sets_ganados_calc_jugador', 'sets_perdidos_calc_jugador'])

    scores_sets = str(sets_str).split(' ')
    
    for score_set_str in scores_sets:
        if not score_set_str.strip(): continue
        try:
            p_jug, p_riv = map(int, score_set_str.split('-'))
            puntos_jugador_total += p_jug
            puntos_rival_total += p_riv
            puntos_por_set_jugador.append(p_jug)
            puntos_por_set_rival.append(p_riv)
            if p_jug > p_riv:
                sets_ganados_detalle_jugador +=1
            elif p_riv > p_jug:
                sets_perdidos_detalle_jugador +=1
        except ValueError:
            pass # Ignorar sets mal formateados
            
    return pd.Series([puntos_jugador_total, puntos_rival_total, 
                      puntos_por_set_jugador, puntos_por_set_rival,
                      sets_ganados_detalle_jugador, sets_perdidos_detalle_jugador], 
                     index=['puntos_jugador_partido', 'puntos_rival_partido', 
                            'puntos_set_jugador_lista', 'puntos_set_rival_lista',
                            'sets_ganados_calc_jugador', 'sets_perdidos_calc_jugador'])

def calcular_rachas(series_victorias):
    """Calcula la racha más larga de victorias y derrotas."""
    max_racha_victorias = 0
    max_racha_derrotas = 0
    racha_actual_victorias = 0
    racha_actual_derrotas = 0
    for gano in series_victorias:
        if gano == 1:
            racha_actual_victorias += 1
            racha_actual_derrotas = 0
        else:
            racha_actual_derrotas += 1
            racha_actual_victorias = 0
        if racha_actual_victorias > max_racha_victorias:
            max_racha_victorias = racha_actual_victorias
        if racha_actual_derrotas > max_racha_derrotas:
            max_racha_derrotas = racha_actual_derrotas
    return max_racha_victorias, max_racha_derrotas

def killer_instinct_stats(df_original):
    """
    Devuelve estadísticas de "killer instinct" y otras métricas avanzadas para cada jugador.
    """
    resultado = {}
    
    # --- Preprocesamiento del DataFrame ---
    df = df_original.copy()
    
    for col_num in ['rating_jugador', 'rating_rival', 'delta', 'delta_total']:
        if col_num in df.columns:
            if df[col_num].dtype == 'object':
                df[col_num] = df[col_num].astype(str).str.replace(',', '.', regex=False).astype(float)
            elif pd.api.types.is_numeric_dtype(df[col_num]):
                pass
            else:
                try:
                    df[col_num] = pd.to_numeric(df[col_num].astype(str).str.replace(',', '.', regex=False))
                except Exception:
                    df[col_num] = pd.to_numeric(df[col_num], errors='coerce')
    
    # Aplicar el cálculo de puntos y sets detallados
    temp_stats = df.apply(calcular_puntos_partido, axis=1)
    df = pd.concat([df, temp_stats], axis=1)
    
    # Parsear la columna 'resultado' para obtener sets_jugador y sets_rival
    parsed_results = df['resultado'].apply(parsear_resultado_partido)
    df['sets_jugador_resultado'] = parsed_results.apply(lambda x: x[0] if x and x[0] is not None else 0)
    df['sets_rival_resultado'] = parsed_results.apply(lambda x: x[1] if x and x[1] is not None else 0)
    
    # Asegurar que 'hora' es usable para ordenar (si existe y es necesario)
    if 'hora' in df.columns and df['hora'].dtype == 'object':
        try:
            df['hora_dt'] = pd.to_datetime(df['hora'], format='%H:%M', errors='coerce').dt.time
        except Exception: # Si falla el formato específico, intenta una conversión más general
            try:
                df['hora_dt'] = pd.to_datetime(df['hora'], errors='coerce').dt.time
            except Exception:
                df['hora_dt'] = pd.NaT # Fallback si no se puede convertir


    for jugador in df['jugador'].unique():
        # Ordenar partidos cronológicamente para rachas y análisis temporal
        # Usar 'hora_dt' si se creó, sino 'hora'. Si 'hora' no existe, solo 'fecha'.
        sort_columns = ['fecha']
        if 'hora_dt' in df.columns:
            sort_columns.append('hora_dt')
        elif 'hora' in df.columns:
            sort_columns.append('hora')
            
        jug_df = df[df['jugador'] == jugador].sort_values(by=sort_columns).copy()
        ki = {}

        # --- II. Métricas Estadísticas Avanzadas ---

        # 1. Consistencia y Volatilidad
        if 'rating_jugador' in jug_df.columns:
             ki['desviacion_estandar_rating_jugador'] = round(jug_df['rating_jugador'].std(), 2) if jug_df['rating_jugador'].notna().any() else None
        if 'delta' in jug_df.columns:
            ki['desviacion_estandar_delta_partido'] = round(jug_df['delta'].std(), 2) if jug_df['delta'].notna().any() else None
        
        racha_victorias, racha_derrotas = calcular_rachas(jug_df['gano'])
        ki['racha_victorias_mas_larga'] = racha_victorias
        ki['racha_derrotas_mas_larga'] = racha_derrotas

        # 2. Rendimiento en Situaciones de Presión ("Clutch Performance")
        
        # Récord en Partidos a 5 Sets (tu lógica original adaptada)
        # 'sets_jugados' se calcula como la suma de sets del jugador y del rival según 'resultado'
        jug_df['total_sets_partido_resultado'] = jug_df['sets_jugador_resultado'] + jug_df['sets_rival_resultado']
        cinco_sets_df = jug_df[jug_df['total_sets_partido_resultado'] >= 5] # Partidos que llegaron al máximo de sets
        
        ki['partidos_a_5_sets_jugados'] = len(cinco_sets_df)
        if not cinco_sets_df.empty:
            ki['victorias_en_5_sets'] = int(cinco_sets_df['gano'].sum())
            ki['derrotas_en_5_sets'] = ki['partidos_a_5_sets_jugados'] - ki['victorias_en_5_sets']
            ki['winrate_en_5_sets'] = round(cinco_sets_df['gano'].mean() * 100, 2) # Tu 'winrate_5sets'
        else:
            ki['victorias_en_5_sets'] = 0
            ki['derrotas_en_5_sets'] = 0
            ki['winrate_en_5_sets'] = None
        
        # Puntos en Sets Decisivos (el último set en partidos a 5 sets)
        puntos_ganados_set_decisivo = []
        puntos_totales_set_decisivo = []
        if not cinco_sets_df.empty:
            for _, row in cinco_sets_df.iterrows():
                if row['puntos_set_jugador_lista'] and len(row['puntos_set_jugador_lista']) == row['total_sets_partido_resultado'] : # Asegurar que hay datos para el último set
                    p_jug_decisivo = row['puntos_set_jugador_lista'][-1]
                    p_riv_decisivo = row['puntos_set_rival_lista'][-1]
                    puntos_ganados_set_decisivo.append(p_jug_decisivo)
                    puntos_totales_set_decisivo.append(p_jug_decisivo + p_riv_decisivo)
            
            if puntos_totales_set_decisivo:
                ki['porcentaje_puntos_ganados_sets_decisivos'] = round((sum(puntos_ganados_set_decisivo) / sum(puntos_totales_set_decisivo)) * 100, 2) if sum(puntos_totales_set_decisivo) > 0 else None
                ki['promedio_puntos_jugador_set_decisivo'] = round(np.mean(puntos_ganados_set_decisivo),2)
            else:
                ki['porcentaje_puntos_ganados_sets_decisivos'] = None
                ki['promedio_puntos_jugador_set_decisivo'] = None
        else:
            ki['porcentaje_puntos_ganados_sets_decisivos'] = None
            ki['promedio_puntos_jugador_set_decisivo'] = None


        # Récord en Sets Apretados (ej. diferencia de 2 puntos, o >= 10 puntos ambos)
        sets_apretados_jugados = 0
        sets_apretados_ganados = 0
        for _, row in jug_df.iterrows():
            for i in range(len(row['puntos_set_jugador_lista'])):
                p_jug = row['puntos_set_jugador_lista'][i]
                p_riv = row['puntos_set_rival_lista'][i]
                es_apretado = (abs(p_jug - p_riv) == 2) or (p_jug >= 10 and p_riv >= 10) # Definición de set apretado
                if es_apretado:
                    sets_apretados_jugados += 1
                    if p_jug > p_riv:
                        sets_apretados_ganados += 1
        
        ki['sets_apretados_jugados'] = sets_apretados_jugados
        ki['sets_apretados_ganados'] = sets_apretados_ganados
        if sets_apretados_jugados > 0:
            ki['porcentaje_victorias_sets_apretados'] = round((sets_apretados_ganados / sets_apretados_jugados) * 100, 2)
        else:
            ki['porcentaje_victorias_sets_apretados'] = None

        # Rendimiento tras Perder/Ganar el Primer Set
        partidos_tras_perder_1er_set = 0
        victorias_tras_perder_1er_set = 0
        partidos_tras_ganar_1er_set = 0
        derrotas_tras_ganar_1er_set = 0
        
        for _, row in jug_df.iterrows():
            if row['puntos_set_jugador_lista']: # Si hay datos del primer set
                p_jug_1er = row['puntos_set_jugador_lista'][0]
                p_riv_1er = row['puntos_set_rival_lista'][0]
                
                if p_jug_1er < p_riv_1er: # Perdió el 1er set
                    partidos_tras_perder_1er_set += 1
                    if row['gano'] == 1:
                        victorias_tras_perder_1er_set += 1
                elif p_jug_1er > p_riv_1er: # Ganó el 1er set
                    partidos_tras_ganar_1er_set += 1
                    if row['gano'] == 0:
                        derrotas_tras_ganar_1er_set += 1 # Partido perdido a pesar de ganar el 1er set
        
        ki['partidos_remontados_tras_perder_1er_set'] = victorias_tras_perder_1er_set
        if partidos_tras_perder_1er_set > 0:
            ki['porcentaje_remontadas_tras_perder_1er_set'] = round((victorias_tras_perder_1er_set / partidos_tras_perder_1er_set) * 100, 2)
        else:
            ki['porcentaje_remontadas_tras_perder_1er_set'] = None
            
        ki['partidos_perdidos_tras_ganar_1er_set'] = derrotas_tras_ganar_1er_set
        if partidos_tras_ganar_1er_set > 0:
            ki['porcentaje_derrotas_tras_ganar_1er_set'] = round((derrotas_tras_ganar_1er_set / partidos_tras_ganar_1er_set) * 100, 2)
        else:
            ki['porcentaje_derrotas_tras_ganar_1er_set'] = None


        # 3. Dominancia y Resistencia
        dif_puntos_sets_ganados = []
        dif_puntos_sets_perdidos = []
        sets_ganados_comodamente = 0 # Ej. diferencia >= 4
        sets_perdidos_estrepitosamente = 0 # Ej. diferencia >= 4
        total_sets_ganados_jugador = 0
        total_sets_perdidos_jugador_detalle = 0

        for _, row in jug_df.iterrows():
            for i in range(len(row['puntos_set_jugador_lista'])):
                p_jug = row['puntos_set_jugador_lista'][i]
                p_riv = row['puntos_set_rival_lista'][i]
                diff = p_jug - p_riv
                if p_jug > p_riv: # Set ganado por el jugador
                    total_sets_ganados_jugador +=1
                    dif_puntos_sets_ganados.append(diff)
                    if diff >= 4: sets_ganados_comodamente += 1
                elif p_riv > p_jug: # Set perdido por el jugador
                    total_sets_perdidos_jugador_detalle +=1
                    dif_puntos_sets_perdidos.append(diff) # Será negativo
                    if diff <= -4: sets_perdidos_estrepitosamente += 1
        
        ki['promedio_diferencial_puntos_sets_ganados'] = round(np.mean(dif_puntos_sets_ganados), 2) if dif_puntos_sets_ganados else None
        ki['promedio_diferencial_puntos_sets_perdidos'] = round(np.mean(dif_puntos_sets_perdidos), 2) if dif_puntos_sets_perdidos else None
        
        ki['porcentaje_sets_ganados_comodamente'] = round((sets_ganados_comodamente / total_sets_ganados_jugador) * 100, 2) if total_sets_ganados_jugador > 0 else None
        ki['porcentaje_sets_perdidos_estrepitosamente'] = round((sets_perdidos_estrepitosamente / total_sets_perdidos_jugador_detalle) * 100, 2) if total_sets_perdidos_jugador_detalle > 0 else None

        # Métricas que ya tenías en killer_instinct_stats
        # Win Rate en finales (ya estaba, lo dejo para mantener consistencia si lo usabas)
        finales_df = jug_df[jug_df['ronda'].str.lower().str.contains("final", na=False)] # tu `finales`
        ki['winrate_finales_original'] = round(finales_df['gano'].mean() * 100, 2) if not finales_df.empty else None
        ki['finales_jugadas_original'] = len(finales_df) if not finales_df.empty else 0

        # Victorias viniendo desde atrás (>1 set abajo en el marcador de sets) - Tu lógica original
        def fue_remontada_sets_marcador(row_inner):
            sets_scores_str = str(row_inner['sets']).split()
            sets_ganados_jug = 0
            sets_ganados_riv = 0
            estuvo_abajo_por_dos_sets = False
            for s_str in sets_scores_str:
                try:
                    p_j, p_r = map(int, s_str.split('-'))
                    if sets_ganados_riv - sets_ganados_jug >= 2: # Estuvo abajo por 2 o más sets
                        estuvo_abajo_por_dos_sets = True
                    if p_j > p_r: sets_ganados_jug += 1
                    elif p_r > p_j: sets_ganados_riv += 1
                except: continue
            return estuvo_abajo_por_dos_sets and row_inner['gano'] == 1

        jug_df['remontada_marcador_sets'] = jug_df.apply(fue_remontada_sets_marcador, axis=1)
        ki['victorias_remontando_2_sets_abajo_marcador'] = int(jug_df['remontada_marcador_sets'].sum())
        # Porcentaje de partidos donde remontó estando 2 sets abajo vs total de partidos jugados
        ki['porcentaje_partidos_remontando_2_sets_abajo'] = round(jug_df['remontada_marcador_sets'].mean() * 100, 2) if not jug_df.empty else 0


        # Conversión match point (proxy) - Tu lógica original
        def cerro_match_point_proxy(row_inner):
            try:
                if row_inner['gano'] == 1 and row_inner['puntos_set_jugador_lista']:
                    ultimo_set_p_jug = row_inner['puntos_set_jugador_lista'][-1]
                    ultimo_set_p_riv = row_inner['puntos_set_rival_lista'][-1]
                    # Ganó el último set, y este último set fue por 2 o más puntos de diferencia
                    if ultimo_set_p_jug > ultimo_set_p_riv and (ultimo_set_p_jug - ultimo_set_p_riv) >= 2:
                        return 1
            except: pass
            return 0 # Si no ganó, o no hay datos, o no cerró con claridad
        
        jug_df['convirtio_match_point_proxy'] = jug_df.apply(cerro_match_point_proxy, axis=1)
        # Porcentaje de victorias donde el último set fue ganado por >=2 puntos
        victorias_df = jug_df[jug_df['gano'] == 1]
        if not victorias_df.empty:
            ki['match_point_conversion_pct_proxy'] = round(victorias_df['convirtio_match_point_proxy'].sum() / len(victorias_df) * 100, 2)
        else:
            ki['match_point_conversion_pct_proxy'] = None


        # 6. Métricas de Torneo Avanzadas (Ejemplo: Tasa de conversión Grupo a Final)
        participaciones_grupo = jug_df[jug_df['ronda'].str.lower().str.strip() == 'gr']['torneo'].nunique()
        participaciones_final = jug_df[jug_df['ronda'].str.lower().str.strip() == 'final']['torneo'].nunique()
        if participaciones_grupo > 0:
            ki['tasa_conversion_grupo_a_final'] = round((participaciones_final / participaciones_grupo) * 100, 2)
        else:
            ki['tasa_conversion_grupo_a_final'] = None
            
        resultado[jugador] = ki
    return resultado