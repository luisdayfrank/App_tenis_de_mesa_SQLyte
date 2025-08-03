import pandas as pd
import datetime # No será usado directamente para el filtro, pero es bueno tenerlo para referencia de tipos de fecha
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMessageBox, QGroupBox, QPushButton, QScrollArea, QComboBox, QApplication
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QClipboard
from db_manager import cargar_historial_sqlite
from stat_core import resumen_global
from stat_ki import killer_instinct_stats
from stat_streaks import streaks_stats
from stat_evolution import evolution_stats
from stat_opponents import opponents_stats
from stat_rating import calificacion_jugador
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
import matplotlib.pyplot as plt

class VisualizacionJugadoresWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setLayout(QVBoxLayout()) # [cite: 24]
        self.layout().setAlignment(Qt.AlignTop) # [cite: 24]

        self.titulo = QLabel("<b>Visualización de Jugadores</b>") # [cite: 25]
        self.titulo.setAlignment(Qt.AlignCenter) # [cite: 25]
        self.layout().addWidget(self.titulo) # [cite: 25]

        # Filtro de tiempo ELIMINADO
        # self.filtro_tiempo = QComboBox()
        # self.filtro_tiempo.addItems([
        # "Todos",
        # "Últimos 6 meses",
        # "Últimos 3 meses",
        # "Mes actual"
        # ])
        # self.filtro_tiempo.currentIndexChanged.connect(self.refrescar_filtrado_modulos) # ELIMINADO
        # self.layout().addWidget(self.filtro_tiempo) # ELIMINADO

        # Buscador
        self.buscador = QLineEdit() # [cite: 26]
        self.buscador.setPlaceholderText("Buscar jugador...") # [cite: 26]
        self.buscador.textChanged.connect(self.filtrar_jugadores) # [cite: 26]
        self.layout().addWidget(self.buscador) # [cite: 26]

        # Listado de jugadores
        self.lista_jugadores = QListWidget() # [cite: 26]
        self.lista_jugadores.currentRowChanged.connect(self.seleccionar_jugador_por_indice) # [cite: 27]
        self.layout().addWidget(self.lista_jugadores) # [cite: 27]

        # Navegación tipo ficha
        nav_layout = QHBoxLayout() # [cite: 27]
        self.btn_prev = QPushButton("◀") # [cite: 27]
        self.btn_prev.clicked.connect(self.prev_jugador) # [cite: 27]
        nav_layout.addWidget(self.btn_prev) # [cite: 27]
        self.ficha_nombre = QLabel() # [cite: 27]
        self.ficha_nombre.setAlignment(Qt.AlignCenter) # [cite: 27]
        self.ficha_nombre.setStyleSheet("font-size: 16px; font-weight: bold;") # [cite: 27]
        nav_layout.addWidget(self.ficha_nombre, stretch=1) # [cite: 28]
        self.btn_next = QPushButton("▶") # [cite: 28]
        self.btn_next.clicked.connect(self.next_jugador) # [cite: 28]
        nav_layout.addWidget(self.btn_next) # [cite: 28]
        self.layout().addLayout(nav_layout) # [cite: 28]

        # ---- Botón copiar todo ----
        boton_layout = QHBoxLayout() # [cite: 28]
        boton_layout.setAlignment(Qt.AlignRight) # [cite: 28]
        self.btn_copiar = QPushButton("Copiar todo") # [cite: 28]
        self.btn_copiar.clicked.connect(self.copiar_todas_estadisticas) # [cite: 28]
        boton_layout.addWidget(self.btn_copiar) # [cite: 29]
        self.layout().addLayout(boton_layout) # [cite: 29]

        # ---- SCROLL AREA para fichas de estadísticas ----
        self.scroll_area = QScrollArea() # [cite: 29]
        self.scroll_area.setWidgetResizable(True) # [cite: 29]
        self.scroll_content = QWidget() # [cite: 29]
        self.fichas_layout = QVBoxLayout(self.scroll_content) # [cite: 29]
        self.scroll_area.setWidget(self.scroll_content) # [cite: 29]
        self.layout().addWidget(self.scroll_area) # [cite: 29]

        # FICHA CALIFICACION (número grande)
        self.ficha_rating = QGroupBox("Calificación Global") # [cite: 29]
        self.ficha_rating.setLayout(QVBoxLayout()) # [cite: 30]
        self.rating_label = QLabel("—") # [cite: 30]
        self.rating_label.setAlignment(Qt.AlignCenter) # [cite: 30]
        self.rating_label.setStyleSheet("font-size: 56px; font-weight: bold; color: #1976D2;") # [cite: 30]
        self.ficha_rating.layout().addWidget(self.rating_label) # [cite: 31]
        self.fichas_layout.addWidget(self.ficha_rating) # [cite: 31]

        # Ficha resumen global
        self.ficha_resumen = QGroupBox("Resumen Global") # [cite: 31]
        self.ficha_resumen.setLayout(QVBoxLayout()) # [cite: 31]
        self.stats_label = QLabel("Selecciona un jugador para ver su ficha.") # [cite: 31]
        self.stats_label.setAlignment(Qt.AlignTop) # [cite: 31]
        self.stats_label.setWordWrap(True) # [cite: 31]
        self.stats_label.setTextInteractionFlags(Qt.TextSelectableByMouse) # [cite: 31]
        self.ficha_resumen.layout().addWidget(self.stats_label) # [cite: 31]
        self.fichas_layout.addWidget(self.ficha_resumen) # [cite: 32]

        # Ficha Killer Instinct
        self.ficha_ki = QGroupBox("Killer Instinct") # [cite: 32]
        self.ficha_ki.setLayout(QVBoxLayout()) # [cite: 32]
        self.ki_label = QLabel() # [cite: 32]
        self.ki_label.setAlignment(Qt.AlignTop) # [cite: 32]
        self.ki_label.setWordWrap(True) # [cite: 32]
        self.ki_label.setTextInteractionFlags(Qt.TextSelectableByMouse) # [cite: 32]
        self.ficha_ki.layout().addWidget(self.ki_label) # [cite: 32]
        self.fichas_layout.addWidget(self.ficha_ki) # [cite: 32]

        # Ficha Rachas
        self.ficha_streaks = QGroupBox("Rachas") # [cite: 32]
        self.ficha_streaks.setLayout(QVBoxLayout()) # [cite: 33]
        self.streaks_label = QLabel() # [cite: 33]
        self.streaks_label.setAlignment(Qt.AlignTop) # [cite: 33]
        self.streaks_label.setWordWrap(True) # [cite: 33]
        self.streaks_label.setTextInteractionFlags(Qt.TextSelectableByMouse) # [cite: 33]
        self.ficha_streaks.layout().addWidget(self.streaks_label) # [cite: 33]
        self.fichas_layout.addWidget(self.ficha_streaks) # [cite: 33]

        # Ficha Evolución (con gráfico)
        self.ficha_evo = QGroupBox("Evolución de Rating (mensual)") # [cite: 33]
        self.ficha_evo.setLayout(QVBoxLayout()) # [cite: 33]
        self.evo_label = QLabel() # [cite: 34]
        self.evo_label.setAlignment(Qt.AlignTop) # [cite: 34]
        self.evo_label.setWordWrap(True) # [cite: 34]
        self.evo_label.setTextInteractionFlags(Qt.TextSelectableByMouse) # [cite: 34]
        self.ficha_evo.layout().addWidget(self.evo_label) # [cite: 34]
        self.evo_canvas = None  # Canvas de matplotlib # [cite: 34]
        self.fichas_layout.addWidget(self.ficha_evo) # [cite: 34]

        # Ficha Momentum (rachas recientes, con gráfico)
        self.ficha_momentum = QGroupBox("Momentum (últimos 20 partidos)") # [cite: 34]
        self.ficha_momentum.setLayout(QVBoxLayout()) # [cite: 34]
        self.momentum_label = QLabel() # [cite: 35]
        self.momentum_label.setAlignment(Qt.AlignTop) # [cite: 35]
        self.momentum_label.setWordWrap(True) # [cite: 35]
        self.momentum_label.setTextInteractionFlags(Qt.TextSelectableByMouse) # [cite: 35]
        self.ficha_momentum.layout().addWidget(self.momentum_label) # [cite: 35]
        self.momentum_canvas = None # [cite: 35]
        self.fichas_layout.addWidget(self.ficha_momentum) # [cite: 35]

        # Ficha Rivales
        self.ficha_opponents = QGroupBox("Principales Rivales") # [cite: 35]
        self.ficha_opponents.setLayout(QVBoxLayout()) # [cite: 35]
        self.opponents_label = QLabel() # [cite: 35]
        self.opponents_label.setAlignment(Qt.AlignTop) # [cite: 36]
        self.opponents_label.setWordWrap(True) # [cite: 36]
        self.opponents_label.setTextInteractionFlags(Qt.TextSelectableByMouse) # [cite: 36]
        self.ficha_opponents.layout().addWidget(self.opponents_label) # [cite: 36]
        self.fichas_layout.addWidget(self.ficha_opponents) # [cite: 36]

        # Data
        self.df = None # [cite: 36]
        self.jugadores = [] # [cite: 36]
        self.jugadores_filtrados = [] # [cite: 36]
        self.indice_actual = -1 # [cite: 36]

        # SCROLL MEMORY
        self.last_scroll = 0 # [cite: 36]

        self.cargar_jugadores() # [cite: 37]

    def cargar_jugadores(self):
        try:
            self.df = cargar_historial_sqlite("data/historial_jugadores.db") # [cite: 37]
            if self.df is None or self.df.empty:
                self.lista_jugadores.clear() # [cite: 37]
                self.stats_label.setText("No hay datos en la base de datos.") # [cite: 37]
                self.ficha_nombre.setText("") # [cite: 38]
                return
            self.jugadores = sorted(self.df["jugador"].unique()) # [cite: 38]
            self.filtrar_jugadores() # [cite: 38]
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error cargando base de datos:\n{e}") # [cite: 38]

    def filtrar_jugadores(self):
        texto = self.buscador.text().lower() # [cite: 39]
        self.jugadores_filtrados = [j for j in self.jugadores if texto in j.lower()] # [cite: 39]
        self.lista_jugadores.blockSignals(True) # [cite: 39]
        self.lista_jugadores.clear() # [cite: 39]
        self.lista_jugadores.addItems(self.jugadores_filtrados) # [cite: 39]
        self.lista_jugadores.blockSignals(False) # [cite: 39]
        if self.jugadores_filtrados:
            if self.indice_actual >= len(self.jugadores_filtrados) or self.indice_actual < 0 :
                 self.indice_actual = 0
            self.lista_jugadores.setCurrentRow(self.indice_actual)
            # mostrar_ficha_jugador será llamado por el currentRowChanged signal si el índice cambia
            # o si es la primera vez (índice 0). Si el índice no cambia, pero el filtro sí,
            # necesitamos llamar explícitamente.
            if self.lista_jugadores.currentRow() == self.indice_actual: # Si el row no cambió, forzar la actualización
                 self.mostrar_ficha_jugador(self.indice_actual)
        else:
            self.indice_actual = -1
            self.ficha_nombre.setText("") # [cite: 40]
            self.stats_label.setText("No hay jugadores que coincidan con la búsqueda.") # [cite: 40]
            self.ki_label.setText("") # [cite: 40]
            self.streaks_label.setText("") # [cite: 40]
            self.evo_label.setText("") # [cite: 40]
            self.opponents_label.setText("") # [cite: 40]
            self.momentum_label.setText("") # [cite: 41]
            self.rating_label.setText("—") # [cite: 41]
            self._clear_evo_canvas()
            self._clear_momentum_canvas()

    def seleccionar_jugador_por_indice(self, row):
        self.last_scroll = self.scroll_area.verticalScrollBar().value() # [cite: 41]
        if row >= 0 and row < len(self.jugadores_filtrados): # [cite: 41]
            self.indice_actual = row # [cite: 41]
            self.mostrar_ficha_jugador(row) # [cite: 41]
        self.scroll_area.verticalScrollBar().setValue(self.last_scroll) # [cite: 42]

    # def refrescar_filtrado_modulos(self): # ELIMINADO
        # if self.indice_actual >= 0 and self.indice_actual < len(self.jugadores_filtrados):
            # self.mostrar_ficha_jugador(self.indice_actual)

    # def get_df_filtrado_tiempo(self, df_original_jugador): # ELIMINADO
        # ... toda la función eliminada ...

    def mostrar_ficha_jugador(self, indice):
        if not self.jugadores_filtrados or not (0 <= indice < len(self.jugadores_filtrados)):
            self.ficha_nombre.setText("")
            self.stats_label.setText("Selecciona un jugador para ver su ficha.")
            self.ki_label.setText("")
            self.streaks_label.setText("")
            self.evo_label.setText("")
            self.momentum_label.setText("")
            self.opponents_label.setText("")
            self.rating_label.setText("—")
            self._clear_evo_canvas()
            self._clear_momentum_canvas()
            return

        jugador = self.jugadores_filtrados[indice] # [cite: 44]
        self.ficha_nombre.setText(jugador) # [cite: 44]

        if self.df is not None and jugador in self.df["jugador"].unique(): # [cite: 44]
            df_jugador_original = self.df[self.df["jugador"] == jugador] # [cite: 45]
            
            # YA NO SE FILTRA POR TIEMPO AQUÍ, USAMOS TODOS LOS DATOS DEL JUGADOR
            df_para_stats = df_jugador_original.copy() # Usar una copia para evitar modificar el original

            # CALIFICACION GLOBAL
            if not df_para_stats.empty:
                try:
                    calificacion, _ = calificacion_jugador( # [cite: 45]
                        df_para_stats,
                        resumen_global,
                        killer_instinct_stats,
                        streaks_stats
                    )
                    self.rating_label.setText(f"{calificacion:.2f}") # [cite: 45]
                except Exception as e:
                    # print(f"Error en calificacion_jugador para {jugador}: {e}") # Para depuración
                    self.rating_label.setText("— E")
            else:
                self.rating_label.setText("— SDJ") # Sin Datos Jugador

            # Todas las demás estadísticas ahora usan df_para_stats
            if not df_para_stats.empty:
                resumen = resumen_global(df_para_stats).get(jugador, {}) # [cite: 46]
                ficha = "<hr><ul style='margin-left: 0; padding-left: 1em;'>" # [cite: 46]
                for key, val in resumen.items(): # [cite: 47]
                    ficha += f"<li><b>{key.replace('_',' ').capitalize()}:</b> {val}</li>" # [cite: 47]
                ficha += "</ul><hr>" # [cite: 47]
                self.stats_label.setText(ficha) # [cite: 47]

                ki = killer_instinct_stats(df_para_stats).get(jugador, {}) # [cite: 47]
                ki_text = "<ul style='margin-left: 0; padding-left: 1em;'>" # [cite: 48]
                for key, val in ki.items(): # [cite: 48]
                    ki_text += f"<li><b>{key.replace('_',' ').capitalize()}:</b> {val}</li>" # [cite: 48]
                ki_text += "</ul>" # [cite: 48]
                self.ki_label.setText(ki_text) # [cite: 48]

                streaks = streaks_stats(df_para_stats) # [cite: 48]
                streaks_j = streaks.get(jugador, {}) # [cite: 49]
                streaks_text = "<ul style='margin-left: 0; padding-left: 1em;'>" # [cite: 49]
                for key, val in streaks_j.items(): # [cite: 50]
                    streaks_text += f"<li><b>{key.replace('_',' ').capitalize()}:</b> {val}</li>" # [cite: 50]
                streaks_text += "</ul>" # [cite: 50]
                self.streaks_label.setText(streaks_text) # [cite: 50]

                self._clear_evo_canvas() # [cite: 50]
                evo = evolution_stats(df_para_stats) # [cite: 51]
                if not evo.empty: # [cite: 51]
                    if jugador in evo.columns:
                        evo_player_data = evo[jugador].tail(12)
                        meses = [mes.strftime('%Y-%m') for mes in evo_player_data.index] # [cite: 51]
                        ratings = [val if pd.notnull(val) else None for val in evo_player_data.values] # [cite: 51]

                        if any(r is not None for r in ratings): # [cite: 52]
                            fig, ax = plt.subplots(figsize=(5,2.5), dpi=90) # [cite: 52]
                            ax.plot(meses, ratings, marker='o', color='#1f77b4') # [cite: 52]
                            ax.set_title('Evolución del Rating') # [cite: 52]
                            ax.set_xlabel('Mes') # [cite: 53]
                            ax.set_ylabel('Rating') # [cite: 53]
                            ax.grid(True, linestyle=':') # [cite: 53]
                            ax.tick_params(axis='x', rotation=45) # [cite: 53]
                            fig.tight_layout() # [cite: 53]
                            self.evo_canvas = FigureCanvas(fig) # [cite: 54]
                            self.ficha_evo.layout().addWidget(self.evo_canvas) # [cite: 54]
                            self.evo_label.setText("") # [cite: 54]
                        else:
                            self.evo_label.setText("Sin datos de rating para graficar.")
                    else:
                         self.evo_label.setText(f"Sin datos de evolución para {jugador}.")
                else:
                    self.evo_label.setText("Sin datos de evolución.") # [cite: 55]

                self._clear_momentum_canvas() # [cite: 55]
                ultimos = df_para_stats.tail(20) # [cite: 55]
                if not ultimos.empty and 'gano' in ultimos.columns: # [cite: 55]
                    resultados = list(ultimos['gano']) # [cite: 55]
                    colores = ['#4CAF50' if res == 1 else '#E53935' if res == 0 else '#9E9E9E' for res in resultados] # [cite: 56]
                    fig, ax = plt.subplots(figsize=(5,1.5), dpi=90) # [cite: 56]
                    ax.bar(range(1, len(resultados)+1), [1]*len(resultados), color=colores, edgecolor='black') # [cite: 56]
                    ax.set_ylim(0, 1.3) # [cite: 56]
                    ax.set_xlim(0.5, len(resultados)+0.5) # [cite: 57]
                    ax.set_yticks([]) # [cite: 57]
                    ax.set_xticks(range(1, len(resultados)+1)) # [cite: 57]
                    ax.set_title('Momentum: últimos 20 partidos (verde=win, rojo=lose)') # [cite: 57]
                    ax.tick_params(axis='x', labelrotation=0) # [cite: 57]
                    fig.tight_layout() # [cite: 57]
                    self.momentum_canvas = FigureCanvas(fig) # [cite: 58]
                    self.ficha_momentum.layout().addWidget(self.momentum_canvas) # [cite: 58]
                    self.momentum_label.setText("") # [cite: 58]
                else:
                    self.momentum_label.setText("Sin datos de momentum.") # [cite: 58]

                opp = opponents_stats(df_para_stats, top_n=5).get(jugador, {}) # [cite: 58]
                rivales = opp.get('top_rivales', {}) # [cite: 59]
                winrates = opp.get('winrate_por_rival', {}) # [cite: 59]
                opp_text = "<table border='1' cellpadding='2'><tr><th>Rival</th><th>Enfrentamientos</th><th>Winrate</th></tr>" # [cite: 59]
                for rival, enfrent in rivales.items(): # [cite: 59]
                    wr = winrates.get(rival, None) # [cite: 59]
                    wr_str = f"{wr*100:.1f}%" if wr is not None else "-" # [cite: 59]
                    opp_text += f"<tr><td>{rival}</td><td>{enfrent}</td><td>{wr_str}</td></tr>" # [cite: 60]
                opp_text += "</table>" # [cite: 60]
                self.opponents_label.setText(opp_text) # [cite: 60]
            else: # df_para_stats is empty
                self.stats_label.setText("Sin datos disponibles para este jugador.")
                self.ki_label.setText("")
                self.streaks_label.setText("")
                self.evo_label.setText("Sin datos disponibles.")
                self.momentum_label.setText("Sin datos disponibles.")
                self.opponents_label.setText("")
                self._clear_evo_canvas()
                self._clear_momentum_canvas()
        else:
            self.ficha_nombre.setText(jugador if jugador else "")
            self.stats_label.setText(f"No se encontraron datos base para el jugador: {jugador}.") # [cite: 60]
            self.ki_label.setText("") # [cite: 60]
            self.streaks_label.setText("") # [cite: 60]
            self.evo_label.setText("") # [cite: 61]
            self.momentum_label.setText("") # [cite: 61]
            self.opponents_label.setText("") # [cite: 61]
            self.rating_label.setText("—") # [cite: 61]
            self._clear_evo_canvas() # [cite: 61]
            self._clear_momentum_canvas() # [cite: 61]

    def copiar_todas_estadisticas(self):
        partes = [] # [cite: 61]
        jugador = self.ficha_nombre.text() # [cite: 62]
        if jugador: # [cite: 62]
            partes.append(f"Jugador: {jugador}\n") # [cite: 62]

        partes.append(f"Calificación Global: {self.rating_label.text()} / 10\n") # [cite: 62]

        partes.append("=== Resumen Global ===") # [cite: 62]
        raw_html_resumen = self.stats_label.text() # [cite: 62]
        clean_text_resumen = raw_html_resumen.replace("<ul>", "").replace("</ul>", "").replace("<hr>", "\n---\n") # [cite: 62]
        clean_text_resumen = clean_text_resumen.replace("<li><b>", "- ").replace("</b>: ", ": ").replace("</li>", "\n") # [cite: 62]
        partes.append(clean_text_resumen.strip()) # [cite: 62]


        partes.append("\n=== Killer Instinct ===") # [cite: 62]
        raw_html_ki = self.ki_label.text() # [cite: 62]
        clean_text_ki = raw_html_ki.replace("<ul>", "").replace("</ul>", "") # [cite: 63]
        clean_text_ki = clean_text_ki.replace("<li><b>", "- ").replace("</b>: ", ": ").replace("</li>", "\n") # [cite: 63]
        partes.append(clean_text_ki.strip())


        partes.append("\n=== Rachas ===") # [cite: 63]
        raw_html_streaks = self.streaks_label.text() # [cite: 63]
        clean_text_streaks = raw_html_streaks.replace("<ul>", "").replace("</ul>", "") # [cite: 63]
        clean_text_streaks = clean_text_streaks.replace("<li><b>", "- ").replace("</b>: ", ": ").replace("</li>", "\n") # [cite: 63]
        partes.append(clean_text_streaks.strip())


        partes.append("\n=== Evolución de Rating (últimos 12 meses) ===") # [cite: 63]
        if self.evo_label.text(): # [cite: 63]
             partes.append(self.evo_label.text())
        else:
             partes.append("(Gráfico de evolución mostrado en la aplicación)")


        partes.append("\n=== Momentum ===") # [cite: 63]
        if self.momentum_label.text(): # [cite: 63]
            partes.append(self.momentum_label.text())
        else:
            partes.append("(Gráfico de momentum mostrado en la aplicación)")


        partes.append("\n=== Principales Rivales ===") # [cite: 64]
        raw_html_opp = self.opponents_label.text() # [cite: 64]
        clean_text_opp = raw_html_opp.replace("<table border='1' cellpadding='2'>", "") # [cite: 64]
        clean_text_opp = clean_text_opp.replace("</table>", "").replace("<tr><th>", "Rival\tEnfrentamientos\tWinrate\n---") # [cite: 64]
        clean_text_opp = clean_text_opp.replace("</th><th>", "\t").replace("</th></tr>", "") # [cite: 64]
        clean_text_opp = clean_text_opp.replace("<tr><td>", "\n").replace("</td><td>", "\t").replace("</td></tr>", "") # [cite: 64]
        partes.append(clean_text_opp.strip()) # [cite: 64]


        texto_final = '\n'.join(partes) # [cite: 64]
        texto_final = texto_final.replace("<br>", "\n").replace("&nbsp;", " ").replace("<br/>", "\n")


        clipboard = QApplication.clipboard() # [cite: 64]
        clipboard.setText(texto_final) # [cite: 64]
        QMessageBox.information(self, "Copiado", "¡Estadísticas copiadas al portapapeles!") # [cite: 64]

    def _clear_evo_canvas(self):
        if self.evo_canvas is not None: # [cite: 64]
            self.ficha_evo.layout().removeWidget(self.evo_canvas) # [cite: 65]
            self.evo_canvas.figure.clear()
            plt.close(self.evo_canvas.figure)
            self.evo_canvas.deleteLater()
            self.evo_canvas = None # [cite: 65]

    def _clear_momentum_canvas(self):
        if self.momentum_canvas is not None: # [cite: 65]
            self.ficha_momentum.layout().removeWidget(self.momentum_canvas) # [cite: 65]
            self.momentum_canvas.figure.clear()
            plt.close(self.momentum_canvas.figure)
            self.momentum_canvas.deleteLater()
            self.momentum_canvas = None # [cite: 65]

    def prev_jugador(self):
        self.last_scroll = self.scroll_area.verticalScrollBar().value() # [cite: 65]
        if self.indice_actual > 0: # [cite: 66]
            self.indice_actual -= 1 # [cite: 66]
            self.lista_jugadores.setCurrentRow(self.indice_actual) # [cite: 66]
        # self.scroll_area.verticalScrollBar().setValue(self.last_scroll) # Ya se maneja en seleccionar_jugador_por_indice

    def next_jugador(self):
        self.last_scroll = self.scroll_area.verticalScrollBar().value() # [cite: 66]
        if self.indice_actual < len(self.jugadores_filtrados) - 1: # [cite: 66]
            self.indice_actual += 1 # [cite: 66]
            self.lista_jugadores.setCurrentRow(self.indice_actual) # [cite: 67]
        # self.scroll_area.verticalScrollBar().setValue(self.last_scroll) # Ya se maneja en seleccionar_jugador_por_indice