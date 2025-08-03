import pandas as pd
import re
from datetime import datetime

def detectar_formato(file_path):
    """
    Detecta si el archivo Excel está en el formato 'organizado' (columnas de BD)
    o 'no organizado' (formato de reporte).
    Retorna 'organizado' o 'no_organizado'.
    """
    try:
        df_primera_hoja = pd.read_excel(file_path, sheet_name=0, header=0)
        columnas = df_primera_hoja.columns
        # Criterios para formato organizado: deben existir estas columnas clave.
        columnas_clave_organizado = ['jugador', 'fecha', 'torneo', 'rival', 'resultado']
        if all(col in columnas for col in columnas_clave_organizado):
            return 'organizado'
        return 'no_organizado'
    except Exception:
        # Si hay algún error leyendo el header, asumimos que no es el formato organizado.
        return 'no_organizado'

def parsear_excel_organizado(file_path):
    """
    Procesa un archivo Excel que ya está en formato de base de datos.
    Cada hoja corresponde a un jugador, y el nombre de la hoja es el 'nombre' completo.
    """
    xls = pd.ExcelFile(file_path)
    historiales = {}
    
    for sheet_name in xls.sheet_names:
        df = pd.read_excel(xls, sheet_name=sheet_name)
        
        # El nombre de la hoja es el nombre completo del jugador
        df['nombre'] = sheet_name 
        
        # Agrupar por el 'jugador' abreviado para mantener la estructura de datos
        for jugador_abbr, group in df.groupby('jugador'):
            if jugador_abbr not in historiales:
                historiales[jugador_abbr] = []
            # Convertir el grupo del dataframe a una lista de diccionarios
            historiales[jugador_abbr].extend(group.to_dict('records'))
            
    return historiales

def parse_excel_historial(file_path):
    """
    Procesa un archivo Excel con el formato original (no organizado).
    Esta función permanece sin cambios.
    """
    xls = pd.ExcelFile(file_path)
    historiales = {}
    for sheet_name in xls.sheet_names:
        df = pd.read_excel(xls, sheet_name=sheet_name, header=None)
        # El nombre de la hoja se usa como el nombre completo del jugador
        nombre_completo_jugador = sheet_name
        partidos = []
        i = 0
        while i < len(df):
            row = df.iloc[i]
            if isinstance(row[0], str) and "Tournament" in row[0]:
                torneo_match = re.match(r'(\d{1,2} [A-Za-z]{3} \d{4}) (\d{1,2}:\d{2})\s*Tournament (.+)', row[0])
                if torneo_match:
                    fecha = torneo_match.group(1)
                    hora_torneo = torneo_match.group(2)
                    torneo = torneo_match.group(3).strip()
                else:
                    fecha = None
                    hora_torneo = None
                    torneo = row[0]

                datos_row = df.iloc[i+1] if i+1 < len(df) else None
                jugador_abbr = str(datos_row[1]).strip() if datos_row is not None and pd.notnull(datos_row[1]) else None
                rating = int(datos_row[4]) if datos_row is not None and pd.notnull(datos_row[4]) and str(datos_row[4]).isdigit() else None
                lugar = str(datos_row[5]).split()[0] if datos_row is not None and pd.notnull(datos_row[5]) else None
                delta_total = float(str(datos_row[8]).replace(',', '.')) if datos_row is not None and pd.notnull(datos_row[8]) else None
                
                i += 3

                while i < len(df):
                    partido_row = df.iloc[i]
                    if isinstance(partido_row[0], str) and "Tournament" in partido_row[0]:
                        break
                    if isinstance(partido_row[0], str) and re.match(r'^\d{1,2}:\d{2}$', partido_row[0]):
                        try:
                            partido = {
                                "nombre": nombre_completo_jugador, # Añadimos el nombre completo
                                "fecha": fecha,
                                "hora_torneo": hora_torneo,
                                "torneo": torneo,
                                "rating_jugador": rating,
                                "posicion": lugar,
                                "delta_total": delta_total,
                                "hora": partido_row[0],
                                "ronda": partido_row[1],
                                "rival": partido_row[2],
                                "rating_rival": int(partido_row[4]) if pd.notnull(partido_row[4]) and str(partido_row[4]).isdigit() else None,
                                "resultado": str(partido_row[6]).replace(' ', '').replace(':', ':') if pd.notnull(partido_row[6]) else None,
                                "sets": str(partido_row[7]).replace('\xa0', ' ').strip() if pd.notnull(partido_row[7]) else None,
                                "delta": float(str(partido_row[8]).replace(',', '.')) if pd.notnull(partido_row[8]) else None,
                            }
                            partidos.append(partido)
                        except Exception as e:
                            pass
                    i += 1
                
                if jugador_abbr: # Usar el nombre abreviado como clave del diccionario
                    historiales[jugador_abbr] = partidos
                continue
            i += 1
    return historiales

def historiales_a_dataframe(historiales):
    all_partidos = []
    for jugador, partidos in historiales.items():
        for partido in partidos:
            partido['jugador'] = jugador
            all_partidos.append(partido)
    return pd.DataFrame(all_partidos)

# Prueba rápida
# if __name__ == "__main__":
#     archivo = "data/historiales/Jugadores.xlsx"
#     historiales = parse_excel_historial(archivo)
#     for jugador, partidos in historiales.items():
#         print(f"\nJugador: {jugador} - Total partidos: {len(partidos)}")
#         for p in partidos[:3]:
#             print(p)
#         print("-" * 40)
