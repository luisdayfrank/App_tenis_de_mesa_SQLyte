import pandas as pd

def opponents_stats(df, top_n=5):
    """Devuelve principales rivales y winrate para cada jugador."""
    resultados = {}
    for jugador in df['jugador'].unique():
        jug_df = df[df['jugador'] == jugador]
        top_rivales = jug_df['rival'].value_counts().head(top_n).to_dict()
        winrate_por_rival = {}
        for rival in top_rivales:
            enfrentamientos = jug_df[jug_df['rival'] == rival]
            ganados = enfrentamientos['gano'].sum()
            total = enfrentamientos['gano'].count()
            winrate_por_rival[rival] = round(ganados/total, 2) if total > 0 else None
        resultados[jugador] = {'top_rivales': top_rivales, 'winrate_por_rival': winrate_por_rival}
    return resultados

def get_h2h_stats(full_df, jugador_a, jugador_b):
    """Calcula estadísticas de enfrentamientos directos (H2H)."""
    df_h2h = full_df[(full_df['jugador'] == jugador_a) & (full_df['rival'] == jugador_b)]
    total = len(df_h2h)
    victorias_a = df_h2h['gano'].sum()
    victorias_b = total - victorias_a
    return {
        'total': total,
        jugador_a: victorias_a,
        jugador_b: victorias_b,
        f'wr_{jugador_a}': victorias_a/total if total > 0 else None,
        f'wr_{jugador_b}': victorias_b/total if total > 0 else None
    }

def get_common_opponents(stats_a, stats_b):
    """Identifica rivales comunes entre dos jugadores."""
    rivals_a = set(stats_a['top_rivales'].keys())
    rivals_b = set(stats_b['top_rivales'].keys())
    comunes = list(rivals_a & rivals_b)
    
    common_data = []
    for rival in comunes:
        count_a = stats_a['top_rivales'].get(rival, 0)
        count_b = stats_b['top_rivales'].get(rival, 0)
        wr_a = stats_a['winrate_por_rival'].get(rival)
        wr_b = stats_b['winrate_por_rival'].get(rival)
        common_data.append({
            'rival': rival,
            'count_j1': count_a,
            'wr_j1': wr_a,
            'count_j2': count_b,
            'wr_j2': wr_b
        })
    
    # Ordenar por la suma de partidos
    common_data.sort(key=lambda x: -(x['count_j1'] + x['count_j2']))
    return common_data[:5]  # Top 5 comunes
