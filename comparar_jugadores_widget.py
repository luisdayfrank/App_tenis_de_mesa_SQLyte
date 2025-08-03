import numpy as np
import pandas as pd
from dialogs import PronosticoDialog
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QGroupBox, QScrollArea, QComboBox, QSizePolicy,
    QCompleter, QPushButton, QMessageBox, QDialog, QRadioButton, QDialogButtonBox
)
from PyQt5.QtCore import Qt, pyqtSignal
# from PyQt5.QtGui import QFontMetrics # No se usa explícitamente, pero _elide_text es similar en concepto
from db_manager import cargar_historial_sqlite, guardar_pronostico
from stat_core import resumen_global
from stat_ki import killer_instinct_stats
from stat_streaks import streaks_stats
from stat_evolution import evolution_stats
from stat_opponents import opponents_stats, get_h2h_stats, get_common_opponents
# Importar la función de calificación
from stat_rating import calificacion_jugador, calcular_probabilidad
from stat_tournaments import tournament_stats
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
import matplotlib.pyplot as plt
import json
from datetime import datetime

class CompararJugadoresWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setLayout(QVBoxLayout()) 

        titulo = QLabel("<b>Comparativa de Jugadores</b>") 
        titulo.setAlignment(Qt.AlignCenter) 
        self.layout().addWidget(titulo) 

        self.df = cargar_historial_sqlite("data/historial_jugadores.db") 
        self.jugadores = sorted(self.df["jugador"].unique()) if self.df is not None and not self.df.empty else [] 

        # --- Buscador de jugadores con autocompletado ---
        panel_selectores = QHBoxLayout() 

        # Buscador 1
        self.buscador_1 = QLineEdit() 
        self.buscador_1.setPlaceholderText("Jugador 1") 
        self.completer_1 = QCompleter(self.jugadores) 
        self.completer_1.setCaseSensitivity(Qt.CaseInsensitive) 
        self.buscador_1.setCompleter(self.completer_1) 
        self.buscador_1.editingFinished.connect(self.refrescar) 
        panel_selectores.addWidget(self.buscador_1, 1) 

        # Espacio central
        vs_label = QLabel("<b>VS</b>") 
        vs_label.setAlignment(Qt.AlignCenter) 
        panel_selectores.addWidget(vs_label, 0) 

        # Buscador 2
        self.buscador_2 = QLineEdit() 
        self.buscador_2.setPlaceholderText("Jugador 2") 
        self.completer_2 = QCompleter(self.jugadores) 
        self.completer_2.setCaseSensitivity(Qt.CaseInsensitive) 
        self.buscador_2.setCompleter(self.completer_2) 
        self.buscador_2.editingFinished.connect(self.refrescar) 
        panel_selectores.addWidget(self.buscador_2, 1) 

        self.layout().addLayout(panel_selectores) 

        # --- Área de comparación (con scroll SOLO VERTICAL) ---
        self.scroll_area = QScrollArea() 
        self.scroll_area.setWidgetResizable(True) 
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff) 
        self.scroll_content = QWidget() 
        self.comparacion_layout = QVBoxLayout(self.scroll_content) 
        self.scroll_content.setLayout(self.comparacion_layout) 
        self.scroll_area.setWidget(self.scroll_content) 
        self.layout().addWidget(self.scroll_area) 

        self.refrescar()
        
        # Variables para almacenar datos actuales
        self.calificacion_j1_actual = None
        self.calificacion_j2_actual = None
        self.probabilidad_j1_actual = None
        self.probabilidad_j2_actual = None
        self.resumen_global_actual = {}
        self.killer_instinct_actual = {}
        self.rachas_actual = {}
        self.torneos_actual = {}
        self.h2h_actual = {}
        self.common_opponents_actual = []
        
        # === FINAL: Botones Actualizar y Crear Pronóstico ===
        botones_layout = QHBoxLayout()
        
        # Botón para actualizar datos
        self.btn_actualizar_datos = QPushButton("Actualizar Datos")
        self.btn_actualizar_datos.clicked.connect(self.actualizar_datos)
        botones_layout.addWidget(self.btn_actualizar_datos)
        
        # Botón para crear pronóstico
        self.btn_crear_pronostico = QPushButton("Crear Pronóstico")
        self.btn_crear_pronostico.clicked.connect(self.guardar_pronostico)
        botones_layout.addWidget(self.btn_crear_pronostico)
        
        self.layout().addLayout(botones_layout)
        
    def tabla_rondas(self, rondas_data, jugador_nombre):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.addWidget(QLabel(f"<b>{self._elide_text(jugador_nombre, 15)}</b>", alignment=Qt.AlignCenter))
        
        html = "<table border='0' cellpadding='4' width='100%' style='border-collapse: collapse;'>"
        html += "<tr style='background: #f0f0f0;'><th>Ronda</th><th>Partidos</th><th>Ganados</th><th>Winrate</th></tr>"
        
        for ronda, stats in rondas_data.items():
            html += f"<tr>"
            html += f"<td>{ronda}</td>"
            html += f"<td align='center'>{stats['partidos']}</td>"
            html += f"<td align='center'>{stats['ganados']}</td>"
            html += f"<td align='center'>{stats['winrate']}%</td>"
            html += f"</tr>"
        
        html += "</table>"
        
        label = QLabel(html)
        layout.addWidget(label)
        return container
    
    def tabla_torneos(self, torneos_data, jugador_nombre):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.addWidget(QLabel(f"<b>{self._elide_text(jugador_nombre, 15)}</b>", alignment=Qt.AlignCenter))
        
        html = "<table border='0' cellpadding='4' width='100%' style='border-collapse: collapse;'>"
        html += "<tr style='background: #f0f0f0;'><th>Torneo</th><th>Partidos</th><th>Ganados</th><th>Winrate</th></tr>"
        
        for torneo, stats in torneos_data.items():
            html += f"<tr>"
            html += f"<td>{self._elide_text(torneo, 25)}</td>"
            html += f"<td align='center'>{stats['partidos']}</td>"
            html += f"<td align='center'>{stats['ganados']}</td>"
            html += f"<td align='center'>{stats['winrate']}%</td>"
            html += f"</tr>"
        
        html += "</table>"
        
        label = QLabel(html)
        layout.addWidget(label)
        return container

    def tabla_combinada_torneos(self, torneos1, torneos2, jugador1_nombre, jugador2_nombre):
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.addWidget(QLabel("<b>Rendimiento en Torneos</b>", alignment=Qt.AlignCenter))
        
        # Obtener todos los torneos únicos de ambos jugadores
        todos_torneos = set()
        if torneos1:
            todos_torneos.update(torneos1.keys())
        if torneos2:
            todos_torneos.update(torneos2.keys())
        
        if not todos_torneos:
            layout.addWidget(QLabel("Sin datos de torneos"))
            return container
        
        html = "<table border='0' cellpadding='4' width='100%' style='border-collapse: collapse;'>"
        html += "<tr style='background: #f0f0f0;'>"
        html += "<th>Torneo</th>"
        html += f"<th colspan='3'>{self._elide_text(jugador1_nombre, 15)}</th>"
        html += f"<th colspan='3'>{self._elide_text(jugador2_nombre, 15)}</th>"
        html += "</tr>"
        html += "<tr style='background: #f0f0f0;'>"
        html += "<th></th>"
        html += "<th>Part.</th><th>Gan.</th><th>WR%</th>"
        html += "<th>Part.</th><th>Gan.</th><th>WR%</th>"
        html += "</tr>"
        
        for torneo in sorted(todos_torneos):
            html += "<tr>"
            html += f"<td>{self._elide_text(torneo, 25)}</td>"
            
            # Datos jugador 1
            if torneo in torneos1:
                stats1 = torneos1[torneo]
                html += f"<td align='center'>{stats1['partidos']}</td>"
                html += f"<td align='center'>{stats1['ganados']}</td>"
                html += f"<td align='center'>{stats1['winrate']}%</td>"
            else:
                html += "<td align='center'>-</td><td align='center'>-</td><td align='center'>-</td>"
            
            # Datos jugador 2
            if torneo in torneos2:
                stats2 = torneos2[torneo]
                html += f"<td align='center'>{stats2['partidos']}</td>"
                html += f"<td align='center'>{stats2['ganados']}</td>"
                html += f"<td align='center'>{stats2['winrate']}%</td>"
            else:
                html += "<td align='center'>-</td><td align='center'>-</td><td align='center'>-</td>"
            
            html += "</tr>"
        
        html += "</table>"
        
        label = QLabel(html)
        layout.addWidget(label)
        return container

    def plot_probabilidad(self, prob_a, prob_b, nombre_a, nombre_b):
        fig, ax = plt.subplots(figsize=(8, 1.5))
        nombre_a_display = self._elide_text(nombre_a, 25)
        nombre_b_display = self._elide_text(nombre_b, 25)

        ax.barh([0], [prob_a], height=0.4, color='#1976D2', label=f"{nombre_a_display}: {prob_a:.1f}%")
        ax.barh([0.5], [prob_b], height=0.4, color='#E53935', label=f"{nombre_b_display}: {prob_b:.1f}%")
        ax.set_xlim(0, 100)
        ax.set_xticks(range(0, 101, 10))
        ax.set_yticks([])
        ax.legend(loc='lower center', bbox_to_anchor=(0.5, -0.3), ncol=2, frameon=False)
        fig.tight_layout(rect=[0, 0.1, 1, 0.95])
        return FigureCanvas(fig)

    def refrescar(self):
        for i in reversed(range(self.comparacion_layout.count())): 
            item = self.comparacion_layout.itemAt(i) 
            widget = item.widget() 
            if widget: 
                widget.setParent(None) 
                widget.deleteLater() 

        jugador1_nombre = self.buscador_1.text().strip() 
        jugador2_nombre = self.buscador_2.text().strip() 

        # Validar jugadores
        if not (jugador1_nombre and jugador2_nombre and \
                jugador1_nombre in self.jugadores and jugador2_nombre in self.jugadores and \
                jugador1_nombre != jugador2_nombre): 
            if jugador1_nombre == jugador2_nombre and jugador1_nombre:
                 info_label = QLabel("Por favor, selecciona dos jugadores diferentes para comparar.")
                 info_label.setAlignment(Qt.AlignCenter)
                 self.comparacion_layout.addWidget(info_label)
            elif not jugador1_nombre or not jugador2_nombre:
                 info_label = QLabel("Por favor, selecciona dos jugadores para comparar.")
                 info_label.setAlignment(Qt.AlignCenter)
                 self.comparacion_layout.addWidget(info_label)
            elif jugador1_nombre not in self.jugadores or jugador2_nombre not in self.jugadores:
                 info_label = QLabel("Uno o ambos jugadores no se encuentran en la base de datos.")
                 info_label.setAlignment(Qt.AlignCenter)
                 self.comparacion_layout.addWidget(info_label)
            return

        df1_original = self.df[self.df["jugador"] == jugador1_nombre].copy() 
        df2_original = self.df[self.df["jugador"] == jugador2_nombre].copy() 

        # === CALIFICACIONES ===
        group_calificaciones = QGroupBox("Calificaciones Globales") 
        calificaciones_layout = QHBoxLayout()
        group_calificaciones.setLayout(calificaciones_layout)

        cal_j1_container = QWidget()
        cal_j1_vbox = QVBoxLayout(cal_j1_container)
        cal_j1_vbox.setAlignment(Qt.AlignCenter)
        lbl_nombre_j1_cal = QLabel(f"<b>{self._elide_text(jugador1_nombre, 20)}</b>")
        lbl_nombre_j1_cal.setAlignment(Qt.AlignCenter)
        rating_label_j1 = QLabel("—")
        rating_label_j1.setAlignment(Qt.AlignCenter)
        rating_label_j1.setStyleSheet("font-size: 48px; font-weight: bold; color: #1976D2;")
        cal_j1_vbox.addWidget(lbl_nombre_j1_cal)
        cal_j1_vbox.addWidget(rating_label_j1)
        calificaciones_layout.addWidget(cal_j1_container)

        cal_j2_container = QWidget()
        cal_j2_vbox = QVBoxLayout(cal_j2_container)
        cal_j2_vbox.setAlignment(Qt.AlignCenter)
        lbl_nombre_j2_cal = QLabel(f"<b>{self._elide_text(jugador2_nombre, 20)}</b>")
        lbl_nombre_j2_cal.setAlignment(Qt.AlignCenter)
        rating_label_j2 = QLabel("—")
        rating_label_j2.setAlignment(Qt.AlignCenter)
        rating_label_j2.setStyleSheet("font-size: 48px; font-weight: bold; color: #E53935;") 
        cal_j2_vbox.addWidget(lbl_nombre_j2_cal)
        cal_j2_vbox.addWidget(rating_label_j2)
        calificaciones_layout.addWidget(cal_j2_container)
        
        self.comparacion_layout.addWidget(group_calificaciones)

        # Reiniciar datos actuales
        self.calificacion_j1_actual = None
        self.calificacion_j2_actual = None
        self.probabilidad_j1_actual = None
        self.probabilidad_j2_actual = None
        self.resumen_global_actual = {}
        self.killer_instinct_actual = {}
        self.rachas_actual = {}
        self.torneos_actual = {}
        self.h2h_actual = {}
        self.common_opponents_actual = []

        # Calcular calificaciones
        cal1, cal2 = None, None
        try:
            if not df1_original.empty:
                cal1, _ = calificacion_jugador(df1_original, resumen_global, killer_instinct_stats, streaks_stats)
                rating_label_j1.setText(f"{cal1:.2f}")
                self.calificacion_j1_actual = cal1
            else:
                rating_label_j1.setText("S/D") 
        except Exception as e:
            rating_label_j1.setText("— E")

        try:
            if not df2_original.empty:
                cal2, _ = calificacion_jugador(df2_original, resumen_global, killer_instinct_stats, streaks_stats)
                rating_label_j2.setText(f"{cal2:.2f}")
                self.calificacion_j2_actual = cal2
            else:
                rating_label_j2.setText("S/D") 
        except Exception as e:
            rating_label_j2.setText("— E")

        # === PROBABILIDAD DE VICTORIA ===
        prob_a, prob_b = 50.0, 50.0
        if not df1_original.empty and not df2_original.empty:
            try:
                probabilidades = calcular_probabilidad(df1_original, df2_original, self.df) 
                prob_a = probabilidades[jugador1_nombre]
                prob_b = probabilidades[jugador2_nombre]
                self.probabilidad_j1_actual = prob_a
                self.probabilidad_j2_actual = prob_b
            except Exception as e:
                pass

        group_prob = QGroupBox("Probabilidad de Victoria")
        group_prob_layout = QVBoxLayout()
        group_prob.setLayout(group_prob_layout)
        
        canvas_prob = self.plot_probabilidad(prob_a, prob_b, jugador1_nombre, jugador2_nombre)
        group_prob_layout.addWidget(canvas_prob)
        self.comparacion_layout.addWidget(group_prob)

        # === RESUMEN GLOBAL ===
        if not df1_original.empty and not df2_original.empty:
            resumen1 = resumen_global(df1_original).get(jugador1_nombre, {}) 
            resumen2 = resumen_global(df2_original).get(jugador2_nombre, {}) 
            
            resumen_keys_set = set(resumen1.keys()) | set(resumen2.keys())
            resumen_keys = sorted(list(resumen_keys_set))

            group_resumen = QGroupBox("Resumen Global") 
            group_resumen.setLayout(QVBoxLayout()) 

            header = QHBoxLayout() 
            lbl_est = QLabel("<b>Estadística</b>") 
            lbl_est.setAlignment(Qt.AlignCenter) 
            lbl_est.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred) 
            lbl_j1 = QLabel(f"<b>{self._elide_text(jugador1_nombre, 20)}</b>") 
            lbl_j1.setAlignment(Qt.AlignCenter) 
            lbl_j1.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred) 
            lbl_j2 = QLabel(f"<b>{self._elide_text(jugador2_nombre, 20)}</b>") 
            lbl_j2.setAlignment(Qt.AlignCenter) 
            lbl_j2.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred) 
            header.addWidget(lbl_est, 2) 
            header.addWidget(lbl_j1, 1) 
            header.addWidget(lbl_j2, 1) 
            group_resumen.layout().addLayout(header) 

            for key in resumen_keys: 
                fila = QHBoxLayout() 
                lbl_key_text = key.replace("_", " ").capitalize()
                lbl_key = QLabel(self._elide_text(lbl_key_text, max_chars=35)) 
                lbl_key.setToolTip(lbl_key_text) 
                lbl_key.setAlignment(Qt.AlignLeft | Qt.AlignVCenter) 
                lbl_key.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred) 
                
                val1_str = str(resumen1.get(key, "N/A")) 
                lbl1 = QLabel(self._elide_text(val1_str, max_chars=15)) 
                lbl1.setToolTip(val1_str)
                lbl1.setAlignment(Qt.AlignCenter) 
                lbl1.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred) 

                val2_str = str(resumen2.get(key, "N/A")) 
                lbl2 = QLabel(self._elide_text(val2_str, max_chars=15)) 
                lbl2.setToolTip(val2_str)
                lbl2.setAlignment(Qt.AlignCenter) 
                lbl2.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred) 
                
                fila.addWidget(lbl_key, 2) 
                fila.addWidget(lbl1, 1) 
                fila.addWidget(lbl2, 1) 
                group_resumen.layout().addLayout(fila) 

            self.comparacion_layout.addWidget(group_resumen) 
            self.resumen_global_actual = {
                jugador1_nombre: resumen1,
                jugador2_nombre: resumen2
            }

        # === KILLER INSTINCT ===
        if not df1_original.empty and not df2_original.empty:
            ki1 = killer_instinct_stats(df1_original).get(jugador1_nombre, {}) 
            ki2 = killer_instinct_stats(df2_original).get(jugador2_nombre, {}) 
            ki_keys_set = set(ki1.keys()) | set(ki2.keys())
            ki_keys = sorted(list(ki_keys_set))

            group_ki = QGroupBox("Killer Instinct") 
            group_ki.setLayout(QVBoxLayout()) 
            header_ki = QHBoxLayout() 
            header_ki.addWidget(QLabel("<b>Estadística</b>"), 2) 
            header_ki.addWidget(QLabel(f"<b>{self._elide_text(jugador1_nombre, 20)}</b>"), 1) 
            header_ki.addWidget(QLabel(f"<b>{self._elide_text(jugador2_nombre, 20)}</b>"), 1) 
            group_ki.layout().addLayout(header_ki) 
            for key in ki_keys: 
                fila = QHBoxLayout() 
                lbl_key_text = key.replace("_", " ").capitalize()
                lbl_key_ki = QLabel(self._elide_text(lbl_key_text, max_chars=32)) 
                lbl_key_ki.setToolTip(lbl_key_text)
                fila.addWidget(lbl_key_ki, 2) 
                
                val1_ki_str = str(ki1.get(key, "N/A")) 
                lbl1_ki = QLabel(self._elide_text(val1_ki_str, max_chars=15)) 
                lbl1_ki.setToolTip(val1_ki_str)
                fila.addWidget(lbl1_ki, 1) 

                val2_ki_str = str(ki2.get(key, "N/A")) 
                lbl2_ki = QLabel(self._elide_text(val2_ki_str, max_chars=15)) 
                lbl2_ki.setToolTip(val2_ki_str)
                fila.addWidget(lbl2_ki, 1) 
                group_ki.layout().addLayout(fila) 
            self.comparacion_layout.addWidget(group_ki)
            self.killer_instinct_actual = {
                jugador1_nombre: ki1,
                jugador2_nombre: ki2
            }

        # === RACHAS ===
        if not df1_original.empty and not df2_original.empty:
            streak1 = streaks_stats(df1_original).get(jugador1_nombre, {}) 
            streak2 = streaks_stats(df2_original).get(jugador2_nombre, {}) 
            streak_keys_set = set(streak1.keys()) | set(streak2.keys())
            streak_keys = sorted(list(streak_keys_set))
            
            group_rachas = QGroupBox("Rachas") 
            group_rachas.setLayout(QVBoxLayout()) 
            header_rachas = QHBoxLayout() 
            header_rachas.addWidget(QLabel("<b>Estadística</b>"), 2) 
            header_rachas.addWidget(QLabel(f"<b>{self._elide_text(jugador1_nombre, 20)}</b>"), 1) 
            header_rachas.addWidget(QLabel(f"<b>{self._elide_text(jugador2_nombre, 20)}</b>"), 1) 
            group_rachas.layout().addLayout(header_rachas) 
            for key in streak_keys: 
                fila = QHBoxLayout() 
                lbl_key_text = key.replace("_", " ").capitalize()
                lbl_key_streak = QLabel(self._elide_text(lbl_key_text, max_chars=32)) 
                lbl_key_streak.setToolTip(lbl_key_text)
                fila.addWidget(lbl_key_streak, 2) 
                
                val1_streak_str = str(streak1.get(key, "N/A")) 
                lbl1_streak = QLabel(self._elide_text(val1_streak_str, max_chars=15)) 
                lbl1_streak.setToolTip(val1_streak_str)
                fila.addWidget(lbl1_streak, 1) 

                val2_streak_str = str(streak2.get(key, "N/A")) 
                lbl2_streak = QLabel(self._elide_text(val2_streak_str, max_chars=15)) 
                lbl2_streak.setToolTip(val2_streak_str)
                fila.addWidget(lbl2_streak, 1) 
                group_rachas.layout().addLayout(fila) 
            self.comparacion_layout.addWidget(group_rachas) 
            self.rachas_actual = {
                jugador1_nombre: streak1,
                jugador2_nombre: streak2
            }
                
        # === TORNEOS ===
        torneos1 = {}
        torneos2 = {}
        
        if not df1_original.empty and not df2_original.empty:
            torneos1 = tournament_stats(df1_original)
            torneos2 = tournament_stats(df2_original)
            self.torneos_actual = {
                jugador1_nombre: torneos1,
                jugador2_nombre: torneos2
            }
            
            # Último torneo
            group_ultimo_torneo = QGroupBox("Último Torneo")
            ultimo_torneo_layout = QHBoxLayout()
            
            # Jugador 1
            container_j1 = QWidget()
            layout_j1 = QVBoxLayout(container_j1)
            if 'ultimo_torneo' in torneos1:
                ultimo = torneos1['ultimo_torneo']
                layout_j1.addWidget(QLabel(f"<b>{self._elide_text(jugador1_nombre, 15)}</b>"))
                layout_j1.addWidget(QLabel(f"Fecha: {ultimo['fecha']}"))
                layout_j1.addWidget(QLabel(f"Torneo: {self._elide_text(ultimo['nombre'], 25)}"))
                layout_j1.addWidget(QLabel(f"Posición: {ultimo['posicion']}"))
                layout_j1.addWidget(QLabel(f"Rating: {ultimo['rating']}"))
            else:
                layout_j1.addWidget(QLabel("Sin datos de torneos"))
            ultimo_torneo_layout.addWidget(container_j1)
            
            # Jugador 2
            container_j2 = QWidget()
            layout_j2 = QVBoxLayout(container_j2)
            if 'ultimo_torneo' in torneos2:
                ultimo = torneos2['ultimo_torneo']
                layout_j2.addWidget(QLabel(f"<b>{self._elide_text(jugador2_nombre, 15)}</b>"))
                layout_j2.addWidget(QLabel(f"Fecha: {ultimo['fecha']}"))
                layout_j2.addWidget(QLabel(f"Torneo: {self._elide_text(ultimo['nombre'], 25)}"))
                layout_j2.addWidget(QLabel(f"Posición: {ultimo['posicion']}"))
                layout_j2.addWidget(QLabel(f"Rating: {ultimo['rating']}"))
            else:
                layout_j2.addWidget(QLabel("Sin datos de torneos"))
            ultimo_torneo_layout.addWidget(container_j2)
            
            group_ultimo_torneo.setLayout(ultimo_torneo_layout)
            self.comparacion_layout.addWidget(group_ultimo_torneo)
            
            # Estadísticas por ronda
            if 'rondas' in torneos1 or 'rondas' in torneos2:
                group_rondas = QGroupBox("Rendimiento por Ronda")
                rondas_layout = QHBoxLayout()
                
                # Tabla para Jugador 1
                if 'rondas' in torneos1:
                    tabla_j1 = self.tabla_rondas(torneos1['rondas'], jugador1_nombre)
                    rondas_layout.addWidget(tabla_j1)
                else:
                    rondas_layout.addWidget(QLabel(f"{jugador1_nombre}: Sin datos"))
                
                # Tabla para Jugador 2
                if 'rondas' in torneos2:
                    tabla_j2 = self.tabla_rondas(torneos2['rondas'], jugador2_nombre)
                    rondas_layout.addWidget(tabla_j2)
                else:
                    rondas_layout.addWidget(QLabel(f"{jugador2_nombre}: Sin datos"))
                
                group_rondas.setLayout(rondas_layout)
                self.comparacion_layout.addWidget(group_rondas)
            
            # Nueva tabla combinada para tipos de torneo
            torneos1_data = torneos1.get('torneos', {}) if torneos1 else {}
            torneos2_data = torneos2.get('torneos', {}) if torneos2 else {}

            if torneos1_data or torneos2_data:
                group_torneos = QGroupBox("Rendimiento por Tipo de Torneo")
                torneos_layout = QVBoxLayout()
                tabla_combinada = self.tabla_combinada_torneos(
                    torneos1_data, 
                    torneos2_data, 
                    jugador1_nombre, 
                    jugador2_nombre
                )
                torneos_layout.addWidget(tabla_combinada)
                group_torneos.setLayout(torneos_layout)
                self.comparacion_layout.addWidget(group_torneos)
                
        # === EVOLUCIÓN RATING ===
        evo1 = evolution_stats(df1_original) 
        evo2 = evolution_stats(df2_original) 
        
        show_evo = False
        if not df1_original.empty and evo1 is not None and not evo1.empty and jugador1_nombre in evo1.columns and not evo1[jugador1_nombre].dropna().empty:
            show_evo = True
        if not df2_original.empty and evo2 is not None and not evo2.empty and jugador2_nombre in evo2.columns and not evo2[jugador2_nombre].dropna().empty:
            show_evo = True

        if show_evo:
            group_evo = QGroupBox("Evolución Rating") 
            group_evo_layout = QHBoxLayout() 
            group_evo.setLayout(group_evo_layout) 
            
            canvas1 = self.plot_evo_canvas(evo1 if not df1_original.empty else pd.DataFrame(), jugador1_nombre) 
            canvas2 = self.plot_evo_canvas(evo2 if not df2_original.empty else pd.DataFrame(), jugador2_nombre) 
            
            group_evo_layout.addWidget(canvas1) 
            group_evo_layout.addWidget(canvas2) 
            self.comparacion_layout.addWidget(group_evo) 

        # === MOMENTUM ===
        ult1 = df1_original.tail(20) 
        ult2 = df2_original.tail(20) 
        
        show_momentum = False
        if not ult1.empty and 'gano' in ult1.columns:
            show_momentum = True
        if not ult2.empty and 'gano' in ult2.columns:
            show_momentum = True
            
        if show_momentum:
            group_momentum = QGroupBox("Momentum (últimos 20 partidos)") 
            group_momentum_layout = QHBoxLayout() 
            group_momentum.setLayout(group_momentum_layout) 
            
            canvas_mom1 = self.plot_momentum_canvas(ult1, jugador1_nombre) 
            canvas_mom2 = self.plot_momentum_canvas(ult2, jugador2_nombre) 
            
            group_momentum_layout.addWidget(canvas_mom1) 
            group_momentum_layout.addWidget(canvas_mom2) 
            self.comparacion_layout.addWidget(group_momentum) 
      
        # === PRINCIPALES RIVALES ===
        show_opp = False
        opp1_data, opp2_data = None, None
        opp1_full_data = {}
        opp2_full_data = {}

        if not df1_original.empty:
            opp1_stats_result = opponents_stats(df1_original, top_n=5)
            if jugador1_nombre in opp1_stats_result:
                 opp1_data = opp1_stats_result[jugador1_nombre].get('top_rivales')
                 if opp1_data and len(opp1_data) > 0:
                    show_opp = True
                    opp1_full_data = opp1_stats_result[jugador1_nombre]
        
        if not df2_original.empty:
            opp2_stats_result = opponents_stats(df2_original, top_n=5)
            if jugador2_nombre in opp2_stats_result:
                opp2_data = opp2_stats_result[jugador2_nombre].get('top_rivales')
                if opp2_data and len(opp2_data) > 0:
                    show_opp = True
                    opp2_full_data = opp2_stats_result[jugador2_nombre]

        if show_opp:
            group_opp = QGroupBox("Principales Rivales") 
            group_opp_layout = QHBoxLayout() 
            group_opp.setLayout(group_opp_layout) 
            group_opp_layout.addWidget(self.rivales_table(opp1_full_data, jugador1_nombre)) 
            group_opp_layout.addWidget(self.rivales_table(opp2_full_data, jugador2_nombre)) 
            self.comparacion_layout.addWidget(group_opp) 

        # === ENFRENTAMIENTOS DIRECTOS (H2H) ===
        h2h_data = get_h2h_stats(self.df, jugador1_nombre, jugador2_nombre)
        if h2h_data['total'] > 0:
            group_h2h = QGroupBox("Enfrentamientos Directos")
            h2h_layout = QVBoxLayout()
            
            wr_j1 = h2h_data.get(f'wr_{jugador1_nombre}')
            wr_j2 = h2h_data.get(f'wr_{jugador2_nombre}')
            
            html = """<table border='0' cellpadding='4' width='100%' style='border-collapse: collapse;'>
                <tr style='background: #f0f0f0;'><th>Jugador</th><th>Victorias</th><th>Total</th><th>Winrate</th></tr>"""
            
            html += f"""<tr style='background: #fff;'>
                <td>{self._elide_text(jugador1_nombre, 15)}</td>
                <td align='center'>{h2h_data[jugador1_nombre]}</td>
                <td align='center'>{h2h_data['total']}</td>
                <td align='center'>{(wr_j1*100 if wr_j1 is not None else 0):.1f}%</td>
            </tr>"""
            
            html += f"""<tr style='background: #f9f9f9;'>
                <td>{self._elide_text(jugador2_nombre, 15)}</td>
                <td align='center'>{h2h_data[jugador2_nombre]}</td>
                <td align='center'>{h2h_data['total']}</td>
                <td align='center'>{(wr_j2*100 if wr_j2 is not None else 0):.1f}%</td>
            </tr></table>"""
            
            lbl_h2h = QLabel(html)
            h2h_layout.addWidget(lbl_h2h)
            group_h2h.setLayout(h2h_layout)
            self.comparacion_layout.addWidget(group_h2h)
            self.h2h_actual = h2h_data
                
        # === RIVALES COMUNES ===
        common_opponents = get_common_opponents(opp1_full_data, opp2_full_data) if opp1_full_data and opp2_full_data else []
        if common_opponents:
            group_common = QGroupBox("Rivales Comunes (Top 5)")
            layout_common = QHBoxLayout()
            
            # Tabla para Jugador 1
            html_j1 = """<table border='0' cellpadding='3' width='100%'><tr><th colspan='3' style='background: #1976D2; color: white;'>""" + \
                f"{self._elide_text(jugador1_nombre, 15)}</th></tr>"
            html_j1 += "<tr><th>Rival</th><th>Part.</th><th>WR%</th></tr>"
            for rival in common_opponents:
                html_j1 += f"""<tr>
                    <td>{self._elide_text(rival['rival'], 12)}</td>
                    <td align='center'>{rival['count_j1']}</td>
                    <td align='center'>{rival['wr_j1']*100 if rival['wr_j1'] else '-'}%</td>
                </tr>"""
            html_j1 += "</table>"
            
            # Tabla para Jugador 2
            html_j2 = """<table border='0' cellpadding='3' width='100%'><tr><th colspan='3' style='background: #E53935; color: white;'>""" + \
                f"{self._elide_text(jugador2_nombre, 15)}</th></tr>"
            html_j2 += "<tr><th>Rival</th><th>Part.</th><th>WR%</th></tr>"
            for rival in common_opponents:
                html_j2 += f"""<tr>
                    <td>{self._elide_text(rival['rival'], 12)}</td>
                    <td align='center'>{rival['count_j2']}</td>
                    <td align='center'>{rival['wr_j2']*100 if rival['wr_j2'] else '-'}%</td>
                </tr>"""
            html_j2 += "</table>"
            
            lbl_j1 = QLabel(html_j1)
            lbl_j2 = QLabel(html_j2)
            layout_common.addWidget(lbl_j1)
            layout_common.addWidget(lbl_j2)
            group_common.setLayout(layout_common)
            self.comparacion_layout.addWidget(group_common)
            self.common_opponents_actual = common_opponents
                
    def _elide_text(self, text, max_chars=30): 
        text = str(text) 
        if len(text) > max_chars: 
            return text[:max_chars-2] + "…" 
        return text 

    def plot_evo_canvas(self, evo_df, jugador_nombre): 
        fig, ax = plt.subplots(figsize=(3.2, 2), dpi=90) 
        ax.set_title(f'Rating {self._elide_text(jugador_nombre, 15)}') 
        
        meses = []
        ratings = []

        if evo_df is not None and not evo_df.empty and jugador_nombre in evo_df.columns: 
            evo_data = evo_df[jugador_nombre].dropna().tail(12) 
            if not evo_data.empty:
                if isinstance(evo_data.index, pd.PeriodIndex):
                    meses = [str(p) for p in evo_data.index]
                elif pd.api.types.is_datetime64_any_dtype(evo_data.index):
                    meses = [mes.strftime('%Y-%m') for mes in evo_data.index] 
                else:
                    try:
                        meses = [str(idx) for idx in evo_data.index]
                    except Exception:
                        meses = []

                if meses:
                    ratings = [val if pd.notnull(val) else None for val in evo_data.values] 
                    if any(r is not None for r in ratings): 
                        ax.plot(meses, ratings, marker='o', color='#1f77b4') 
                        ax.set_xlabel('Mes', fontsize=8) 
                        ax.set_ylabel('Rating', fontsize=8)
                        ax.grid(True, linestyle=':') 
                        ax.tick_params(axis='x', rotation=45, labelsize=7) 
                        ax.tick_params(axis='y', labelsize=7)
                    else:
                        ax.text(0.5, 0.5, "S/D Rating", ha='center', va='center', transform=ax.transAxes)
                else:
                    ax.text(0.5, 0.5, "S/D Eje X", ha='center', va='center', transform=ax.transAxes)
            else:
                ax.text(0.5, 0.5, "S/D Evolución", ha='center', va='center', transform=ax.transAxes)
        else:
             ax.text(0.5, 0.5, "S/D Evolución", ha='center', va='center', transform=ax.transAxes)

        fig.tight_layout(pad=0.5) 
        canvas = FigureCanvas(fig) 
        canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding) 
        return canvas 

    def plot_momentum_canvas(self, ultimos_df, jugador_nombre): 
        fig, ax = plt.subplots(figsize=(3.2, 1.2), dpi=90) 
        ax.set_title(f'Momentum {self._elide_text(jugador_nombre, 15)}')

        if ultimos_df is not None and not ultimos_df.empty and 'gano' in ultimos_df.columns: 
            resultados = list(ultimos_df['gano']) 
            if resultados:
                colores = ['#4CAF50' if res == 1 else '#E53935' if res == 0 else '#9E9E9E' for res in resultados] 
                ax.bar(range(1, len(resultados)+1), [1]*len(resultados), color=colores, edgecolor='black') 
                ax.set_ylim(0, 1.3) 
                ax.set_xlim(0.5, len(resultados)+0.5) 
                ax.set_yticks([]) 
                ax.set_xticks(range(1, len(resultados)+1)) 
                ax.tick_params(axis='x', labelrotation=0, labelsize=7) 
            else:
                ax.text(0.5, 0.5, "S/D Momentum", ha='center', va='center', transform=ax.transAxes)
        else:
            ax.text(0.5, 0.5, "S/D Momentum", ha='center', va='center', transform=ax.transAxes)
        
        fig.tight_layout(pad=0.5) 
        canvas = FigureCanvas(fig) 
        canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding) 
        return canvas 

    def rivales_table(self, opp_data, jugador_nombre): 
        table_container = QWidget()
        table_layout = QVBoxLayout(table_container)
        table_layout.setContentsMargins(0,0,0,0)

        title_label = QLabel(f"<b>Rivales de {self._elide_text(jugador_nombre, 15)}</b>")
        title_label.setAlignment(Qt.AlignCenter)
        table_layout.addWidget(title_label)

        rivales = opp_data.get('top_rivales', {}) 
        winrates = opp_data.get('winrate_por_rival', {}) 
        
        if not rivales:
            lbl_no_data = QLabel("Sin datos de rivales")
            lbl_no_data.setAlignment(Qt.AlignCenter)
            table_layout.addWidget(lbl_no_data)
            return table_container

        html = "<table border='0' cellpadding='3' cellspacing='0' width='98%' style='margin: auto; border-collapse: collapse;'>"
        html += "<tr style='background-color: #f0f0f0;'><th>Rival</th><th>Part.</th><th>WR%</th></tr>" 
        
        row_color_1 = "#ffffff"
        row_color_2 = "#f9f9f9"
        
        for i, (rival, enfrent) in enumerate(rivales.items()): 
            wr = winrates.get(rival, None) 
            wr_str = f"{wr*100:.0f}" if wr is not None else "-" 
            rival_display = self._elide_text(rival, 12) 
            
            current_color = row_color_1 if i % 2 == 0 else row_color_2
            html += f"<tr style='background-color: {current_color};'><td title='{rival}'>{rival_display}</td><td style='text-align:center;'>{enfrent}</td><td style='text-align:center;'>{wr_str}</td></tr>" 
        html += "</table>" 
        
        lbl = QLabel(html) 
        lbl.setWordWrap(False) 
        lbl.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        table_layout.addWidget(lbl)
        return table_container

    def guardar_pronostico(self):
            jugador1_nombre = self.buscador_1.text().strip()
            jugador2_nombre = self.buscador_2.text().strip()

            # Validar jugadores
            if not (jugador1_nombre and jugador2_nombre and \
                    jugador1_nombre in self.jugadores and jugador2_nombre in self.jugadores and \
                    jugador1_nombre != jugador2_nombre): # [cite: 109]
                QMessageBox.warning(self, "Error", "Selecciona dos jugadores válidos y diferentes")
                return

            # Validar datos básicos de comparación
            if self.calificacion_j1_actual is None or self.calificacion_j2_actual is None: # [cite: 110]
                QMessageBox.warning(self, "Error", "No hay datos de calificación suficientes para crear pronóstico") # [cite: 110]
                return

            # --- INICIO DE LA MODIFICACIÓN ---
            dialog = PronosticoDialog(jugador1_nombre, jugador2_nombre, self)
            if dialog.exec_() == QDialog.Accepted:
                pronostico_extra_data = dialog.get_data()

                if pronostico_extra_data["odds_jugador1"] is None or \
                   pronostico_extra_data["odds_jugador2"] is None or \
                   pronostico_extra_data["overround"] is None:
                    QMessageBox.warning(self, "Error", "Los odds ingresados no son válidos. El pronóstico no se guardó.")
                    return
            else:
                # El usuario canceló el diálogo
                QMessageBox.information(self, "Cancelado", "La creación del pronóstico fue cancelada.")
                return
            # --- FIN DE LA MODIFICACIÓN ---

            # Recopilar datos existentes
            pronostico_dict = {
                'jugador1': jugador1_nombre,
                'jugador2': jugador2_nombre,
                'calificacion_j1': self.calificacion_j1_actual,
                'calificacion_j2': self.calificacion_j2_actual,
                'probabilidad_j1': self.probabilidad_j1_actual, # [cite: 111]
                'probabilidad_j2': self.probabilidad_j2_actual, # [cite: 111]
                'resumen_global': self.resumen_global_actual, # [cite: 111]
                'killer_instinct': self.killer_instinct_actual, # [cite: 111]
                'rachas': self.rachas_actual, # [cite: 111]
                'torneos': self.torneos_actual, # [cite: 111]
                'h2h': self.h2h_actual, # [cite: 111]
                'common_opponents': self.common_opponents_actual, # [cite: 112]
                # --- INICIO DE LA MODIFICACIÓN: Agregar nuevos datos ---
                'ganador_pronosticado': pronostico_extra_data['ganador_pronosticado'],
                'odds_jugador1': pronostico_extra_data['odds_jugador1'],
                'odds_jugador2': pronostico_extra_data['odds_jugador2'],
                'overround': pronostico_extra_data['overround']
                # --- FIN DE LA MODIFICACIÓN ---
            }

            # Función de conversión
            def convert_to_native(obj):
                if isinstance(obj, np.integer):
                    return int(obj)
                elif isinstance(obj, np.floating):
                    return float(obj)
                elif isinstance(obj, np.ndarray): # [cite: 113]
                    return obj.tolist() # [cite: 113]
                elif isinstance(obj, dict): # [cite: 113]
                    return {k: convert_to_native(v) for k, v in obj.items()} # [cite: 113]
                elif isinstance(obj, list): # [cite: 113]
                    return [convert_to_native(item) for item in obj] # [cite: 113]
                else: # [cite: 114]
                    return obj # [cite: 114]

            # Convertir todos los valores en el diccionario
            pronostico_dict = {k: convert_to_native(v) for k, v in pronostico_dict.items()} # [cite: 114]
        
            # Guardar en DB
            try:
                guardar_pronostico("data/historial_jugadores.db", pronostico_dict) # Esta función en db_manager.py debe ser actualizada
                QMessageBox.information(self, "Pronóstico Guardado", "El pronóstico se ha guardado correctamente") # [cite: 115]
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo guardar el pronóstico: {str(e)}")

            
    def actualizar_datos(self):
        """Recarga la base de datos y actualiza la lista de jugadores"""
        # Recargar el DataFrame desde la base de datos
        self.df = cargar_historial_sqlite("data/historial_jugadores.db")
        
        # Actualizar la lista de jugadores
        if self.df is not None and not self.df.empty:
            self.jugadores = sorted(self.df["jugador"].unique())
        else:
            self.jugadores = []
            
        # Actualizar los completadores de los QLineEdit
        self.completer_1 = QCompleter(self.jugadores)
        self.completer_1.setCaseSensitivity(Qt.CaseInsensitive)
        self.buscador_1.setCompleter(self.completer_1)
        
        self.completer_2 = QCompleter(self.jugadores)
        self.completer_2.setCaseSensitivity(Qt.CaseInsensitive)
        self.buscador_2.setCompleter(self.completer_2)
        
        # Mostrar mensaje de confirmación
        QMessageBox.information(
            self, 
            "Datos Actualizados", 
            f"Base de datos recargada con éxito.\n{len(self.jugadores)} jugadores disponibles."
        )
        
        # Actualizar la vista
        self.refrescar()
