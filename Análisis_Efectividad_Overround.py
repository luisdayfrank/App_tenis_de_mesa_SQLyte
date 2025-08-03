import pandas as pd
import math
import sqlite3
import numpy as np

DB_NAME = "data/historial_jugadores.db"

def cargar_partidos(db_path=DB_NAME):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute(
        'SELECT jugador1, jugador2, odds_jugador1, odds_jugador2, overround, sets_resultado, calificacion_j1, calificacion_j2 FROM pronosticos'
    )
    data = cursor.fetchall()
    conn.close()
    columns = [
        "jugador1", "jugador2", "odds_jugador1", "odds_jugador2", "overround",
        "sets_resultado", "calificacion_j1", "calificacion_j2"
    ]
    return pd.DataFrame(data, columns=columns)

def determinar_ganador_real(sets_resultado, jugador1, jugador2):
    if not sets_resultado or ':' not in sets_resultado:
        return None
    try:
        sets_j1, sets_j2 = map(int, sets_resultado.split(':'))
        if sets_j1 > sets_j2:
            return jugador1
        elif sets_j2 > sets_j1:
            return jugador2
        else:
            return None
    except Exception:
        return None

def get_overround_bucket(overround_value, step_size):
    if overround_value is None or pd.isna(overround_value):
        return None
    try:
        ov = float(overround_value)
        if ov <= 0: return None
        bucket_id = math.floor((ov - 0.01) / step_size)
        lower_bound = bucket_id * step_size + 0.01
        upper_bound = bucket_id * step_size + step_size
        return f"{lower_bound:.2f}-{upper_bound:.2f}"
    except:
        return None

def analizar_favorito_odds_vs_overround(db_path=DB_NAME, overround_step=0.5):
    df = cargar_partidos(db_path)
    df = df.dropna(subset=["jugador1", "jugador2", "odds_jugador1", "odds_jugador2", "overround", "sets_resultado", "calificacion_j1", "calificacion_j2"])

    # --- Definiciones básicas ---
    df["favorito"] = df.apply(lambda row: row["jugador1"] if row["odds_jugador1"] < row["odds_jugador2"] else row["jugador2"], axis=1)
    df["cuota_favorito"] = df.apply(lambda row: row["odds_jugador1"] if row["favorito"] == row["jugador1"] else row["odds_jugador2"], axis=1)
    df["calif_favorito"] = df.apply(lambda row: row["calificacion_j1"] if row["favorito"] == row["jugador1"] else row["calificacion_j2"], axis=1)
    df["calif_no_favorito"] = df.apply(lambda row: row["calificacion_j2"] if row["favorito"] == row["jugador1"] else row["calificacion_j1"], axis=1)
    
    df["favorito_mayor_calif"] = df["calif_favorito"] > df["calif_no_favorito"]
    df["favorito_menor_calif"] = df["calif_favorito"] < df["calif_no_favorito"]

    # --- Determinar resultados reales y condiciones de victoria ---
    df["ganador_real"] = df.apply(lambda row: determinar_ganador_real(row["sets_resultado"], row["jugador1"], row["jugador2"]), axis=1)
    
    df["favorito_gana"] = df["ganador_real"] == df["favorito"]
    df["favorito_mayor_calif_gana"] = df["favorito_gana"] & df["favorito_mayor_calif"]
    df["favorito_menor_calif_gana"] = df["favorito_gana"] & df["favorito_menor_calif"]

    df["no_favorito_gana"] = df["ganador_real"] != df["favorito"]
    df["no_favorito_mayor_calif_gana"] = df["no_favorito_gana"] & df["favorito_menor_calif"]
    df["no_favorito_menor_calif_gana"] = df["no_favorito_gana"] & df["favorito_mayor_calif"]

    # --- Agrupación por Overround ---
    df["overround_bucket"] = df["overround"].apply(lambda o: get_overround_bucket(o, overround_step))
    df = df.dropna(subset=["overround_bucket"])

    # PASO 1: Agrupar y agregar los conteos
    resumen_calculos = df.groupby("overround_bucket").agg(
        num_partidos=('favorito', 'count'),
        num_favorito_gana=('favorito_gana', 'sum'),
        num_no_favorito_gana=('no_favorito_gana', 'sum'), # Contador de victorias del no favorito
        num_fav_mayor_calif_gana=('favorito_mayor_calif_gana', 'sum'),
        num_fav_menor_calif_gana=('favorito_menor_calif_gana', 'sum'),
        num_no_fav_mayor_calif_gana=('no_favorito_mayor_calif_gana', 'sum'),
        num_no_fav_menor_calif_gana=('no_favorito_menor_calif_gana', 'sum'),
        cuota_media_favorito=('cuota_favorito', 'mean'),
    ).reset_index()

    # PASO 2: Calcular los porcentajes con la lógica de desglose
    calc = resumen_calculos
    
    # Porcentaje general de victorias del favorito sobre el total de partidos
    calc["Acierto favorito (%)"] = np.where(calc["num_partidos"] > 0, 100 * calc["num_favorito_gana"] / calc["num_partidos"], 0.0)

    # --- LÓGICA DE CÁLCULO CORREGIDA ---
    # Del TOTAL de victorias del FAVORITO, qué % fue con mayor/menor calificación
    calc["Acierto favorito mayor calif (%)"] = np.where(calc["num_favorito_gana"] > 0, 100 * calc["num_fav_mayor_calif_gana"] / calc["num_favorito_gana"], 0.0)
    calc["Acierto favorito menor calif (%)"] = np.where(calc["num_favorito_gana"] > 0, 100 * calc["num_fav_menor_calif_gana"] / calc["num_favorito_gana"], 0.0)

    # Del TOTAL de victorias del NO FAVORITO, qué % fue con mayor/menor calificación
    calc["Acierto no favorito mayor calif (%)"] = np.where(calc["num_no_favorito_gana"] > 0, 100 * calc["num_no_fav_mayor_calif_gana"] / calc["num_no_favorito_gana"], 0.0)
    calc["Acierto no favorito menor calif (%)"] = np.where(calc["num_no_favorito_gana"] > 0, 100 * calc["num_no_fav_menor_calif_gana"] / calc["num_no_favorito_gana"], 0.0)

    # PASO 3: Seleccionar y renombrar las columnas para la presentación final
    columnas_finales = [
        "overround_bucket",
        "Nº partidos",
        "Acierto favorito (%)",
        "Acierto favorito mayor calif (%)",
        "Acierto favorito menor calif (%)",
        "Acierto no favorito mayor calif (%)",
        "Acierto no favorito menor calif (%)",
        "Cuota media favorito"
    ]
    
    resumen = calc.rename(columns={"num_partidos": "Nº partidos", "cuota_media_favorito": "Cuota media favorito"})
    resumen = resumen[columnas_finales]

    # Redondear para mejor presentación
    for col in columnas_finales[2:]:
        resumen[col] = resumen[col].round(2)

    return resumen

if __name__ == "__main__":
    paso = 0.10
    print(f"Análisis objetivo con paso de overround: {paso}\n")
    df = analizar_favorito_odds_vs_overround(overround_step=paso)
    print(df)
