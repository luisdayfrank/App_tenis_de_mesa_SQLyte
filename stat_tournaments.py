import pandas as pd
from collections import defaultdict
from datetime import datetime

def tournament_stats(df):
    """
    Devuelve estadísticas de torneos para un jugador, incluyendo:
    - Último torneo participado
    - Winrate por tipo de ronda
    - Rendimiento por tipo de torneo
    """
    if df.empty:
        return {}
    
    # Convertir la columna 'fecha' a datetime
    df = df.copy()
#     df['fecha_dt'] = pd.to_datetime(df['fecha'], format='%d %b %Y')
    # Reemplazar "Arp" por "Apr"
    df['fecha'] = df['fecha'].str.replace('Arp', 'Apr')
    df['fecha_dt'] = pd.to_datetime(df['fecha'], format='%d %b %Y', dayfirst=True)


    # Obtener el último torneo
    df_sorted = df.sort_values(by='fecha_dt', ascending=False)
    last_tournament = df_sorted.iloc[0]
    
    # Estadísticas por tipo de ronda
    round_stats = {}
    round_groups = df.groupby('ronda')
    for ronda, group in round_groups:
        total = len(group)
        won = group['gano'].sum()
        winrate = round(won / total * 100, 1) if total > 0 else 0.0
        round_stats[ronda] = {
            'partidos': total,
            'ganados': int(won),
            'winrate': winrate
        }
    
    # Estadísticas por tipo de torneo
    tournament_stats = defaultdict(lambda: {'partidos': 0, 'ganados': 0})
    for _, row in df.iterrows():
        torneo = row['torneo']
        tournament_stats[torneo]['partidos'] += 1
        tournament_stats[torneo]['ganados'] += row['gano']
    
    # Calcular winrate por torneo
    for torneo, stats in tournament_stats.items():
        stats['winrate'] = round(stats['ganados'] / stats['partidos'] * 100, 1) if stats['partidos'] > 0 else 0.0
    
    return {
        'ultimo_torneo': {
            'fecha': last_tournament['fecha'],
            'nombre': last_tournament['torneo'],
            'posicion': last_tournament['posicion'],
            'rating': last_tournament['rating_jugador']
        },
        'rondas': round_stats,
        'torneos': dict(tournament_stats)
    }