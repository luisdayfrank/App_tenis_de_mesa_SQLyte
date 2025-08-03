import numpy as np
import pandas as pd # Asegurarse de importar pandas si se usa pd.DataFrame o pd.notnull etc.

# Asegúrate de que tus módulos de estadísticas devuelvan las claves necesarias
from stat_core import resumen_global
from stat_ki import killer_instinct_stats
from stat_streaks import streaks_stats
# from stat_evolution import evolution_stats # No usado directamente aquí, pero podría alimentar resumen
# from stat_opponents import opponents_stats # No usado directamente aquí, pero podría alimentar resumen

# --- Funciones de Escala (Modificadas para Suavizado Bayesiano) ---
def scale_percentage_metric(value, rating=800, default_value=0, total_matches=0, prior_matches=5, metric_name="metric"):
    """
    Escala métrica con umbrales dinámicos según rating y aplica suavizado bayesiano.
    metric_name es solo para posible debugging o logging futuro.
    """
    if value is None or pd.isna(value):
        value = default_value

    # NUEVO: Umbrales dinámicos basados en rating (ya presente y es buena práctica)
    if rating > 900:
        good_threshold = 45
        best_threshold = 60
    elif rating > 800:
        good_threshold = 50
        best_threshold = 65
    else: # rating <= 800
        good_threshold = 55
        best_threshold = 70
    
    # Suavizado bayesiano: ajustar valor usando un prior (ej: 50% en prior_matches partidos)
    # MODIFICADO: Aplicar suavizado solo si total_matches es menor que un umbral (ej. 10 o 20)
    # y prior_matches es positivo.
    # Referencia: Punto 2.2 de analisis_codigo_rating_v1
    if total_matches < 20 and prior_matches > 0 : # Umbral aumentado para aplicar suavizado más a menudo
        adjusted_value = (value * total_matches + 50 * prior_matches) / (total_matches + prior_matches)
    else:
        adjusted_value = value
    
    # Escalado normal
    if adjusted_value >= best_threshold:
        factor = (3 / (100 - best_threshold)) if (100 - best_threshold) > 0 else 0
        return np.clip(7 + (adjusted_value - best_threshold) * factor, 7, 10)
    elif adjusted_value >= good_threshold:
        factor = (2 / (best_threshold - good_threshold)) if (best_threshold - good_threshold) > 0 else 0
        return np.clip(5 + (adjusted_value - good_threshold) * factor, 5, 7)
    elif adjusted_value >= good_threshold / 2:
        factor = (3 / (good_threshold - (good_threshold / 2))) if (good_threshold - (good_threshold / 2)) > 0 else 0
        return np.clip(2 + (adjusted_value - (good_threshold / 2)) * factor, 2, 5)
    else:
        factor = (2 / (good_threshold / 2)) if (good_threshold / 2) > 0 else 0
        return np.clip(adjusted_value * factor, 0, 2)

def scale_percentage_metric_lower_is_better(value, good_threshold=20, best_threshold=10, default_value=100, total_matches=0, prior_matches=3, metric_name="metric_lower_better"):
    """
    Escala una métrica de porcentaje (0-100) donde menor es mejor, a una puntuación de 0-10.
    Añadido suavizado bayesiano similar a scale_percentage_metric.
    """
    if value is None or pd.isna(value):
        value = default_value

    # Suavizado bayesiano: Asumimos que un valor "prior" deseable sería bajo, ej. (best_threshold + good_threshold) / 2
    # Esto es una simplificación; un prior más específico podría ser mejor.
    # Aquí el "50" del suavizado anterior no aplica directamente, usamos un valor bajo como "bueno".
    # Referencia: Punto 2.2 de analisis_codigo_rating_v1 (adaptado para "lower is better")
    prior_value_for_lower_is_better = (best_threshold + good_threshold) / 2 # Un valor deseable
    if total_matches < 15 and prior_matches > 0: # Umbral para aplicar suavizado
        adjusted_value = (value * total_matches + prior_value_for_lower_is_better * prior_matches) / (total_matches + prior_matches)
    else:
        adjusted_value = value
    
    value = adjusted_value # Usar el valor ajustado para el escalado

    denominator_best_range = best_threshold
    denominator_good_range = (good_threshold - best_threshold)
    denominator_low_range = (good_threshold * 1.5 - good_threshold)
    denominator_lowest_range = (100 - (good_threshold * 1.5))

    if value <= best_threshold: 
        factor = (3 / denominator_best_range) if denominator_best_range > 0 else 0 
        return np.clip(7 + (best_threshold - value) * factor, 7, 10)
    elif value <= good_threshold: 
        factor = (2 / denominator_good_range) if denominator_good_range > 0 else 0 
        return np.clip(5 + (good_threshold - value) * factor, 5, 7)
    elif value <= good_threshold * 1.5: 
        factor = (3 / denominator_low_range) if denominator_low_range > 0 else 0 
        return np.clip(2 + ((good_threshold * 1.5) - value) * factor, 2, 5)
    else: 
        if denominator_lowest_range <= 0: 
             return 0 
        factor = (2 / denominator_lowest_range) if denominator_lowest_range > 0 else 0
        return np.clip((100 - value) * factor, 0, 2)

def get_head_to_head_score(jugador_a_nombre, jugador_b_nombre, df_historico_completo):
    """
    Calcula ventaja psicológica basada en enfrentamientos previos.
    Retorna el score para el jugador_a y el número total de enfrentamientos.
    """
    if df_historico_completo is None or df_historico_completo.empty:
        return 5.0, 0  # Neutral si no hay datos históricos, 0 enfrentamientos

    df_a_vs_b = df_historico_completo[
        (df_historico_completo['jugador'] == jugador_a_nombre) & (df_historico_completo['rival'] == jugador_b_nombre)
    ]
    df_b_vs_a = df_historico_completo[
        (df_historico_completo['jugador'] == jugador_b_nombre) & (df_historico_completo['rival'] == jugador_a_nombre)
    ]

    wins_a = 0
    losses_a = 0

    if not df_a_vs_b.empty:
        wins_a += df_a_vs_b['gano'].sum()
        losses_a += (df_a_vs_b.shape[0] - df_a_vs_b['gano'].sum())

    if not df_b_vs_a.empty:
        wins_a += (df_b_vs_a.shape[0] - df_b_vs_a['gano'].sum()) 
        losses_a += df_b_vs_a['gano'].sum()
        
    total_enfrentamientos = wins_a + losses_a
    
    if total_enfrentamientos == 0:
        return 5.0, 0
    
    # Suavizado bayesiano (ya presente, es bueno)
    # MODIFICADO: Usar prior_matches_h2h para claridad
    prior_matches_h2h = 3 # Partidos "imaginarios" para el prior
    if total_enfrentamientos < 5: # Aplicar suavizado si hay pocos enfrentamientos reales
        # Asumir 50% de win rate con prior_matches_h2h partidos "imaginarios"
        wins_a_adj = wins_a + (0.5 * prior_matches_h2h)
        total_enfrentamientos_adj = total_enfrentamientos + prior_matches_h2h
        win_rate_a = (wins_a_adj / total_enfrentamientos_adj) * 100
        # El multiplicador del H2H score podría ser menor si hay pocos datos reales
        h2h_impact_factor = 0.15 
    else:
        win_rate_a = (wins_a / total_enfrentamientos) * 100
        h2h_impact_factor = 0.20 # Mayor impacto si hay más datos

    # El score va de 0 a 10, centrado en 5 para 50% winrate.
    # (win_rate_a - 50) da un rango de -50 a 50. Multiplicado por 0.2 (o 0.15) da -10 a 10 (o -7.5 a 7.5).
    # Sumando 5, se centra.
    # Ejemplo: win_rate_a = 100 -> (100-50)*0.2 + 5 = 10+5=15 -> clip a 10
    # Ejemplo: win_rate_a = 0   -> (0-50)*0.2 + 5 = -10+5=-5 -> clip a 0
    # Ejemplo: win_rate_a = 50  -> (50-50)*0.2 + 5 = 0+5=5
    score = np.clip((win_rate_a - 50) * h2h_impact_factor + 5, 0, 10)
    return score, total_enfrentamientos


def pressure_factor(ki_stats):
    """
    Calcula factor de desempeño bajo presión basado en sets ajustados.
    Referencia: Punto 1.3 de analisis_codigo_rating_v1
    """
    # MODIFICADO: Añadir umbral mínimo para sets_apretados_jugados
    min_close_sets_for_pressure_factor = 10 # Umbral mínimo de sets apretados jugados
    
    close_sets = ki_stats.get('sets_apretados_jugados', 0) # Default a 0 si no existe
    won_close = ki_stats.get('sets_apretados_ganados', 0) # Default a 0
    
    if close_sets >= min_close_sets_for_pressure_factor:
        win_ratio = won_close / close_sets
        # Escala de 0.8 a 1.2. Si win_ratio es 0.5, factor es 1.0.
        # Si win_ratio es 1.0, factor es 0.8 + 0.4 = 1.2
        # Si win_ratio es 0.0, factor es 0.8
        return max(0.8, min(1.2, 0.8 + (win_ratio * 0.4)))  
    return 1.0  # Valor neutro si no hay suficientes datos

def common_opponents_adjustment(jugador_a_nombre, jugador_b_nombre, df_historico_completo, resumen_a, resumen_b):
    """
    Calcula ajuste basado en desempeño contra rivales comunes.
    Pondera por número de rivales comunes y calidad (rating) de los jugadores.
    Referencia: Punto 1.2 de analisis_codigo_rating_v1
    """
    if df_historico_completo is None or df_historico_completo.empty:
        return 0, 0 # Ajuste, número de rivales comunes

    rivals_a = set(df_historico_completo[df_historico_completo['jugador'] == jugador_a_nombre]['rival'])
    rivals_b = set(df_historico_completo[df_historico_completo['jugador'] == jugador_b_nombre]['rival'])
    common_rivals = list(rivals_a.intersection(rivals_b)) # Convertir a lista para iterar
    
    num_common_rivals = len(common_rivals)

    if not common_rivals or num_common_rivals == 0:
        return 0, 0

    diff_sum = 0
    # NUEVO: Ponderar por la "calidad" del rival común si tuviéramos su rating.
    # Por ahora, nos enfocaremos en el winrate.
    # También, considerar el número de partidos contra ese rival común.
    
    for rival_nombre in common_rivals:
        # Partidos de A contra el rival común
        partidos_a_vs_rival = df_historico_completo[(df_historico_completo['jugador'] == jugador_a_nombre) & (df_historico_completo['rival'] == rival_nombre)]
        # Partidos de B contra el rival común
        partidos_b_vs_rival = df_historico_completo[(df_historico_completo['jugador'] == jugador_b_nombre) & (df_historico_completo['rival'] == rival_nombre)]

        total_a = partidos_a_vs_rival.shape[0]
        total_b = partidos_b_vs_rival.shape[0]

        # Solo considerar si ambos jugadores han jugado al menos N veces contra el rival común
        min_matches_vs_common_rival = 2 # Umbral
        if total_a >= min_matches_vs_common_rival and total_b >= min_matches_vs_common_rival:
            wins_a = partidos_a_vs_rival['gano'].sum()
            wr_a = (wins_a / total_a) * 100
            
            wins_b = partidos_b_vs_rival['gano'].sum()
            wr_b = (wins_b / total_b) * 100
            
            diff_sum += (wr_a - wr_b)
        else:
            num_common_rivals -=1 # No contar este rival si no hay suficientes partidos
            
    if num_common_rivals == 0: # Si después de filtrar no quedan rivales comunes válidos
        return 0,0

    avg_diff = diff_sum / num_common_rivals
    
    # MODIFICADO: Ajustar el impacto del factor. 0.05 significa que una diferencia de 10% en WR promedio da un ajuste de 0.5 a la probabilidad.
    # El impacto también puede depender del número de rivales comunes.
    # Si hay muchos rivales comunes, el promedio es más robusto.
    impact_factor_common_opp = 0.05 
    if num_common_rivals >= 5:
        impact_factor_common_opp = 0.07 # Mayor impacto si hay muchos rivales comunes
    elif num_common_rivals < 2: # Si solo hay 1 rival común (después de filtrar)
        impact_factor_common_opp = 0.03 # Menor impacto

    adjustment = avg_diff * impact_factor_common_opp
    
    # Limitar el ajuste máximo para evitar distorsiones excesivas
    max_adjustment_common_opp = 5.0 # No más de +/- 5 puntos de probabilidad
    return np.clip(adjustment, -max_adjustment_common_opp, max_adjustment_common_opp), num_common_rivals


def calcular_probabilidad(df_jugador_a, df_jugador_b, df_historico_completo=None):
    """
    Calcula probabilidad con pesos dinámicos y nuevas consideraciones.
    Referencia: Puntos 1.1.1, 1.1.2, 1.1.5, 5.3 de analisis_codigo_rating_v1
    """
    jugador_a_nombre = "Jugador A"
    jugador_b_nombre = "Jugador B"
    resumen_a_data = {}
    resumen_b_data = {}
    ki_a_data = {}
    ki_b_data = {}

    if not df_jugador_a.empty:
        jugador_a_nombre = df_jugador_a["jugador"].iloc[0]
        temp_res_a = resumen_global(df_jugador_a)
        resumen_a_data = temp_res_a.get(jugador_a_nombre, {})
        temp_ki_a = killer_instinct_stats(df_jugador_a)
        ki_a_data = temp_ki_a.get(jugador_a_nombre, {})

    if not df_jugador_b.empty:
        jugador_b_nombre = df_jugador_b["jugador"].iloc[0]
        temp_res_b = resumen_global(df_jugador_b)
        resumen_b_data = temp_res_b.get(jugador_b_nombre, {})
        temp_ki_b = killer_instinct_stats(df_jugador_b)
        ki_b_data = temp_ki_b.get(jugador_b_nombre, {})


    if df_jugador_a.empty or df_jugador_b.empty or not resumen_a_data or not resumen_b_data:
        # print(f"Datos insuficientes para calcular probabilidad entre {jugador_a_nombre} y {jugador_b_nombre}")
        return {
            jugador_a_nombre: 50.0,
            jugador_b_nombre: 50.0,
            "detalle_prob": "Datos insuficientes para uno o ambos jugadores."
        }

    cal_a, det_a = calificacion_jugador(df_jugador_a, resumen_global, killer_instinct_stats, streaks_stats)
    cal_b, det_b = calificacion_jugador(df_jugador_b, resumen_global, killer_instinct_stats, streaks_stats)
    
    cal_a = cal_a if cal_a is not None else 5.0 
    cal_b = cal_b if cal_b is not None else 5.0

    # Probabilidad base solo por diferencia de calificación (rating)
    # El factor 3.0 es un parámetro a calibrar. Un valor más alto da más peso al rating.
    # Referencia: Punto 5.1 de analisis_codigo_rating_v1
    rating_diff_factor = 3.0 
    prob_a_por_rating = 50 + (cal_a - cal_b) * rating_diff_factor 
    prob_a_por_rating = np.clip(prob_a_por_rating, 0, 100) # Asegurar que esté entre 0 y 100

    # --- Ajustes Adicionales a la Probabilidad Base ---
    prob_a_ajustada = prob_a_por_rating
    detalle_calculo = {
        "prob_base_rating_A": round(prob_a_por_rating,1),
        "cal_A": round(cal_a,2),
        "cal_B": round(cal_b,2),
    }

    # 1. Ajuste por Head-to-Head (H2H)
    # Referencia: Punto 1.1.2 de analisis_codigo_rating_v1
    hth_score_a, num_h2h_matches = get_head_to_head_score(jugador_a_nombre, jugador_b_nombre, df_historico_completo)
    detalle_calculo["h2h_score_A"] = round(hth_score_a,2)
    detalle_calculo["num_h2h_matches"] = num_h2h_matches
    
    peso_h2h = 0.15 # Peso base para H2H
    if num_h2h_matches >= 10:
        peso_h2h = 0.25 # Mayor peso si hay muchos enfrentamientos
    elif num_h2h_matches < 3:
        peso_h2h = 0.07 # Menor peso si hay muy pocos
    
    # (hth_score_a - 5) va de -5 a 5. Multiplicado por 2 da de -10 a 10 (puntos de probabilidad)
    ajuste_h2h = (hth_score_a - 5) * 2.0 * peso_h2h / 0.15 # Normalizar el impacto del peso
    prob_a_ajustada += ajuste_h2h
    detalle_calculo["ajuste_h2h"] = round(ajuste_h2h,1)

    # 2. Ajuste por Momentum
    # Referencia: Punto 1.1.3 de analisis_codigo_rating_v1
    momentum_a = det_a.get("momentum_score", 5.0) 
    momentum_b = det_b.get("momentum_score", 5.0) 
    peso_momentum = 0.15
    # (momentum_a - momentum_b) puede ir de -10 a 10. Multiplicado por 1.0 da puntos de probabilidad.
    ajuste_momentum = (momentum_a - momentum_b) * 1.0 * peso_momentum / 0.15
    prob_a_ajustada += ajuste_momentum
    detalle_calculo["momentum_A"] = round(momentum_a,2)
    detalle_calculo["momentum_B"] = round(momentum_b,2)
    detalle_calculo["ajuste_momentum"] = round(ajuste_momentum,1)

    # 3. Ajuste por Factor de Presión
    # Referencia: Punto 1.3 de analisis_codigo_rating_v1
    # Usar los ki_stats completos que ahora se guardan en det_a y det_b
    pressure_a = pressure_factor(det_a.get('ki_dict', {}))
    pressure_b = pressure_factor(det_b.get('ki_dict', {}))
    
    # Aplicar factor de presión de forma relativa si ambos no son 1.0
    if not (pressure_a == 1.0 and pressure_b == 1.0):
        # Normalizar la probabilidad actual antes de aplicar presión
        prob_b_temp = 100 - prob_a_ajustada
        denom_pressure = (prob_a_ajustada * pressure_a) + (prob_b_temp * pressure_b)
        if denom_pressure > 0:
            prob_antes_presion = prob_a_ajustada
            prob_a_ajustada = (prob_a_ajustada * pressure_a) / denom_pressure * 100
            detalle_calculo["ajuste_presion"] = round(prob_a_ajustada - prob_antes_presion,1)
        else:
            detalle_calculo["ajuste_presion"] = 0
    detalle_calculo["pressure_A"] = round(pressure_a,2)
    detalle_calculo["pressure_B"] = round(pressure_b,2)

    # 4. Ajuste por Rivales Comunes
    # Referencia: Punto 1.2 de analisis_codigo_rating_v1
    ajuste_rivales_comunes, num_rivales_comunes = common_opponents_adjustment(
        jugador_a_nombre, jugador_b_nombre, df_historico_completo, resumen_a_data, resumen_b_data
    )
    prob_a_ajustada += ajuste_rivales_comunes
    detalle_calculo["ajuste_rivales_comunes"] = round(ajuste_rivales_comunes,1)
    detalle_calculo["num_rivales_comunes_validos"] = num_rivales_comunes

    # 5. Ajuste por Diferencia de Experiencia
    # Referencia: Punto 1.1.5 de analisis_codigo_rating_v1
    exp_a_partidos = resumen_a_data.get("total_partidos_jugados", 0)
    exp_b_partidos = resumen_b_data.get("total_partidos_jugados", 0)
    exp_a_torneos = resumen_a_data.get("total_torneos_jugados", 0)
    exp_b_torneos = resumen_b_data.get("total_torneos_jugados", 0)

    ajuste_experiencia = 0
    # Considerar si la diferencia es muy grande y uno es novato vs experimentado
    if exp_a_partidos > exp_b_partidos * 2 and exp_b_partidos < 50 : # A mucho más experimentado que B (novato)
        ajuste_experiencia += min(3.0, (exp_a_partidos / max(1,exp_b_partidos * 10))) # Max 3 puntos
    elif exp_b_partidos > exp_a_partidos * 2 and exp_a_partidos < 50: # B mucho más experimentado que A (novato)
        ajuste_experiencia -= min(3.0, (exp_b_partidos / max(1,exp_a_partidos * 10)))

    if exp_a_torneos > exp_b_torneos * 2 and exp_b_torneos < 10 :
        ajuste_experiencia += min(2.0, (exp_a_torneos / max(1,exp_b_torneos * 5))) # Max 2 puntos adicionales
    elif exp_b_torneos > exp_a_torneos * 2 and exp_a_torneos < 10:
        ajuste_experiencia -= min(2.0, (exp_b_torneos / max(1,exp_a_torneos * 5)))
    
    prob_a_ajustada += ajuste_experiencia
    detalle_calculo["ajuste_experiencia"] = round(ajuste_experiencia,1)


    # 6. Limitar la desviación de la probabilidad base por rating
    # Referencia: Punto 5.3 de analisis_codigo_rating_v1
    # Si la calificación base ya es muy desigual (ej. 80/20), los otros factores no deberían revertirla completamente.
    max_desviacion_de_rating_prob = 25.0 # Los factores adicionales no pueden cambiar la prob más de X puntos
    
    diferencia_total_ajustes = prob_a_ajustada - prob_a_por_rating
    if abs(diferencia_total_ajustes) > max_desviacion_de_rating_prob:
        prob_a_ajustada = prob_a_por_rating + np.sign(diferencia_total_ajustes) * max_desviacion_de_rating_prob
        detalle_calculo["limitacion_desviacion_aplicada"] = True


    prob_a_final = np.clip(prob_a_ajustada, 0, 100)
    prob_b_final = 100 - prob_a_final
    
    detalle_calculo["prob_A_final"] = round(prob_a_final,1)
    detalle_calculo["prob_B_final"] = round(prob_b_final,1)

    return {
        jugador_a_nombre: prob_a_final,
        jugador_b_nombre: prob_b_final,
        "detalle_prob": detalle_calculo
    }

def calificacion_jugador(df_jugador, resumen_global_func, killer_instinct_stats_func, streaks_stats_func):
    """
    Calcula la calificación de un jugador priorizando las métricas más efectivas.
    """

    if df_jugador.empty:
        return None, {"error": "DataFrame del jugador vacío."}

    jugador_nombre = df_jugador["jugador"].iloc[0]

    try:
        resumen_dict = resumen_global_func(df_jugador)
        ki_dict = killer_instinct_stats_func(df_jugador)
        streaks_dict = streaks_stats_func(df_jugador)

        resumen = resumen_dict.get(jugador_nombre, {})
        ki = ki_dict.get(jugador_nombre, {})
        streaks = streaks_dict.get(jugador_nombre, {})

        if not resumen or not ki or not streaks:
            return None, {"error": f"Faltan datos estadísticos para {jugador_nombre}"}

    except Exception as e:
        return None, {"error": f"Error al obtener stats para {jugador_nombre}: {e}"}

    # --- 1. Extraer las métricas top ---

    # 1.1 Resumen Global
    rating_inicio = resumen.get("rating_jugador_promedio_torneo_inicio", 850.0) or 850.0
    pct_puntos_ganados = resumen.get("porcentaje_puntos_ganados", 50.0) or 50.0
    diff_rating_vs_rival = resumen.get("diferencia_rating_vs_rival", 0.0) or 0.0
    pct_torneos_ganados = resumen.get("porcentaje_torneos_ganados", 0.0) or 0.0

    # 1.2 Killer Instinct
    pct_pts_set_decisivo = ki.get("porcentaje_puntos_ganados_sets_decisivos", 50.0) or 50.0
    winrate_5_sets = ki.get("winrate_en_5_sets", 50.0) or 50.0

    # 1.3 Otras métricas (menos peso)
    momentum = resumen.get("momentum_delta_acumulado_ultimos_10", 0.0) or 0.0
    total_partidos = resumen.get("total_partidos_jugados", 0) or 0
    experiencia_torneos = resumen.get("total_torneos_jugados", 0) or 0
    volatilidad = resumen.get("desviacion_estandar_delta_partido", 8.0) or 8.0
    racha_max = streaks.get("racha_victorias_mas_larga", 0) or 0

    # --- 2. Normalizar: todas las métricas se llevan a escala 0-10 ---

    # Rating (850 = 5, 1000 = 10, 700 = 0)
    rating_score = np.clip((rating_inicio-700)/30, 0, 10)

    # % Puntos Ganados (50% = 5, 70% = 10, 30% = 0)
    pct_puntos_score = np.clip((pct_puntos_ganados-30)/4, 0, 10)

    # Diferencia de rating vs rival: escalamos como extra (0 = 5, +100 = 10, -100 = 0)
    diff_rating_score = np.clip(5 + (diff_rating_vs_rival/20), 0, 10)

    # % Torneos Ganados (0% = 0, 50% = 5, 100% = 10)
    pct_torneos_ganados_score = np.clip(pct_torneos_ganados/10, 0, 10)

    # KI: % Puntos sets decisivos (50% = 5, 70% = 10, 30% = 0)
    ki_pts_decisivo_score = np.clip((pct_pts_set_decisivo-30)/4, 0, 10)

    # KI: Winrate 5 sets (50% = 5, 70% = 10, 30% = 0)
    ki_winrate_5sets_score = np.clip((winrate_5_sets-30)/4, 0, 10)

    # Momentum: (-10 = 0, 0 = 5, +10 = 10)
    momentum_score = np.clip(5 + momentum/2, 0, 10)

    # Total partidos (0=0, 100=10)
    total_partidos_score = np.clip(total_partidos/10, 0, 10)

    # Experiencia torneos (0=0, 50=10)
    experiencia_torneos_score = np.clip(experiencia_torneos/5, 0, 10)

    # Volatilidad (8 = 5, 4 = 10, 12 = 0)
    if volatilidad <= 4: volatilidad_score = 10
    elif volatilidad >= 12: volatilidad_score = 0
    else: volatilidad_score = np.clip(10 - (volatilidad-4)*1.25, 0, 10)

    # Racha máxima (0=0, 10=10)
    racha_max_score = np.clip(racha_max, 0, 10)

    # --- 3. Definir los pesos (ajusta aquí si quieres) ---

    PESOS = {
        "rating_score": 0.18,
        "pct_puntos_score": 0.18,
        "diff_rating_score": 0.13,
        "pct_torneos_ganados_score": 0.13,
        "ki_pts_decisivo_score": 0.13,
        "ki_winrate_5sets_score": 0.1,
        "momentum_score": 0.05,
        "total_partidos_score": 0.03,
        "experiencia_torneos_score": 0.03,
        "volatilidad_score": 0.02,
        "racha_max_score": 0.02
    }
    # Suma total = 1.0

    # --- 4. Calcular puntaje final ponderado ---
    score_final = (
        rating_score * PESOS["rating_score"] +
        pct_puntos_score * PESOS["pct_puntos_score"] +
        diff_rating_score * PESOS["diff_rating_score"] +
        pct_torneos_ganados_score * PESOS["pct_torneos_ganados_score"] +
        ki_pts_decisivo_score * PESOS["ki_pts_decisivo_score"] +
        ki_winrate_5sets_score * PESOS["ki_winrate_5sets_score"] +
        momentum_score * PESOS["momentum_score"] +
        total_partidos_score * PESOS["total_partidos_score"] +
        experiencia_torneos_score * PESOS["experiencia_torneos_score"] +
        volatilidad_score * PESOS["volatilidad_score"] +
        racha_max_score * PESOS["racha_max_score"]
    )

    score_final = round(np.clip(score_final, 0, 10), 2)

    detalles = {
        "rating_score": round(rating_score, 2),
        "pct_puntos_score": round(pct_puntos_score, 2),
        "diff_rating_score": round(diff_rating_score, 2),
        "pct_torneos_ganados_score": round(pct_torneos_ganados_score, 2),
        "ki_pts_decisivo_score": round(ki_pts_decisivo_score, 2),
        "ki_winrate_5sets_score": round(ki_winrate_5sets_score, 2),
        "momentum_score": round(momentum_score, 2),
        "total_partidos_score": round(total_partidos_score, 2),
        "experiencia_torneos_score": round(experiencia_torneos_score, 2),
        "volatilidad_score": round(volatilidad_score, 2),
        "racha_max_score": round(racha_max_score, 2),
        "CALIFICACION_FINAL": score_final,
        "PESOS_USADOS": PESOS
    }

    return score_final, detalles




