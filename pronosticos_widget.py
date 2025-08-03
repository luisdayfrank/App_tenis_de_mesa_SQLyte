import sqlite3
import json
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QGroupBox, QScrollArea,
    QDialog, QFileDialog, QMessageBox, QApplication
)
from PyQt5.QtCore import Qt, pyqtSignal, QSize
from PyQt5.QtGui import QColor # No se usa QColor directamente, pero es bueno tenerlo por si acaso

# --- IMPORTACIONES CLAVE DE DB_MANAGER ---
from db_manager import cargar_pronosticos, actualizar_resultado_pronostico, eliminar_pronostico_db
# --- IMPORTACIÓN DEL DIÁLOGO ---
from dialogs import RegistrarResultadoDialog # Asegúrate que dialogs.py está en el mismo directorio o en el PYTHONPATH

# --- Widget Personalizado para cada Item de la Lista ---
class PronosticoListItemWidget(QWidget):
    registrar_resultado_signal = pyqtSignal(int, QWidget)
    eliminar_pronostico_signal = pyqtSignal(int, QListWidgetItem)

    def __init__(self, pronostico_tuple_completo, list_item_container, parent=None):
        super().__init__(parent)
        self.pronostico_data = pronostico_tuple_completo
        self.list_item_container = list_item_container
        self.id_pronostico = self.pronostico_data[0] # [cite: 482]

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(5, 3, 5, 3)
        main_layout.setSpacing(5)

        self.info_label = QLabel()
        self.info_label.setWordWrap(True)
        main_layout.addWidget(self.info_label, 1)

        buttons_container = QWidget()
        buttons_layout = QVBoxLayout(buttons_container) # [cite: 483]
        buttons_layout.setContentsMargins(0,0,0,0)
        buttons_layout.setSpacing(2)

        self.btn_registrar = QPushButton("📊")
        self.btn_registrar.setFixedSize(28, 28)
        self.btn_registrar.setToolTip("Registrar Resultado")
        self.btn_registrar.clicked.connect(self._on_registrar_clicked)
        buttons_layout.addWidget(self.btn_registrar)

        self.btn_eliminar = QPushButton("🗑️")
        self.btn_eliminar.setFixedSize(28, 28)
        self.btn_eliminar.setToolTip("Eliminar Pronóstico")
        self.btn_eliminar.clicked.connect(self._on_eliminar_clicked) # [cite: 484]
        buttons_layout.addWidget(self.btn_eliminar)

        main_layout.addWidget(buttons_container)
        self.update_display_data()

    def _on_registrar_clicked(self):
        self.registrar_resultado_signal.emit(self.id_pronostico, self)

    def _on_eliminar_clicked(self):
        self.eliminar_pronostico_signal.emit(self.id_pronostico, self.list_item_container)

    def update_pronostico_data(self, new_pronostico_tuple):
        self.pronostico_data = new_pronostico_tuple
        self.update_display_data()

    def update_display_data(self):
        try: # [cite: 485]
            (id_p, fecha, j1, j2, cal1, cal2, prob1, prob2,
            res_glob, kill_ins, rach, torn, h2h_data, com_opp,
            gan_pred, o1, o2, ovr,
            res_reg, sets_res, pts_res) = self.pronostico_data
        except ValueError:
            print(f"Error desempaquetando datos para pronóstico ID {self.id_pronostico}. Se esperaban 21 campos, se obtuvieron {len(self.pronostico_data)}") # [cite: 486]
            self.info_label.setText("Error: Datos incompletos.")
            return

        fecha_str = fecha.split()[0] if fecha else "N/A"
        cal1_str = f"{cal1:.2f}" if cal1 is not None else "N/A"
        cal2_str = f"{cal2:.2f}" if cal2 is not None else "N/A"
        prob1_str = f"{prob1:.1f}%" if prob1 is not None else "N/A"
        prob2_str = f"{prob2:.1f}%" if prob2 is not None else "N/A" # [cite: 488]

        o1_str = f"{o1}" if o1 is not None else "N/A"
        o2_str = f"{o2}" if o2 is not None else "N/A"
        ovr_str = f"{ovr:.2f}%" if ovr is not None else "N/A"

        texto = f"<b>{j1 or 'Jugador 1'} vs {j2 or 'Jugador 2'}</b> ({fecha_str})\n"
        texto += f"Cal: {cal1_str} vs {cal2_str} | Prob: {prob1_str} vs {prob2_str}\n" # [cite: 489]

        if gan_pred:
            texto += f"Predicción: <b>{gan_pred}</b> | Odds: {o1_str} vs {o2_str} | Overround: {ovr_str}\n" # [cite: 490]

        if res_reg:
            texto += f"Resultado: <b>{res_reg}</b> (Sets: {sets_res or 'N/A'})"

        self.info_label.setText(texto)
        self.set_item_background(res_reg)

    def set_item_background(self, resultado_registrado):
        style = "border-radius: 3px; padding: 2px;" # [cite: 491, 492]
        if resultado_registrado == "Acertado":
            self.setStyleSheet(f"background-color: #d4edda; {style}")
        elif resultado_registrado == "Fallido":
            self.setStyleSheet(f"background-color: #f8d7da; {style}")
        else:
            self.setStyleSheet(f"background-color: #ffffff; {style}")

class PronosticosWidget(QWidget):
    def __init__(self):
        super().__init__() # [cite: 493]
        self.setLayout(QVBoxLayout())
        self.layout().setContentsMargins(10, 10, 10, 10)

        titulo = QLabel("<b>Pronósticos Guardados</b>")
        titulo.setAlignment(Qt.AlignCenter)
        titulo.setStyleSheet("font-size: 16px; font-weight: bold; margin-bottom: 10px;")
        self.layout().addWidget(titulo)

        self.lista_pronosticos = QListWidget()
        self.lista_pronosticos.setStyleSheet("""
            QListWidget {
                background-color: #f8f9fa;
                border: 1px solid #dee2e6;
                border-radius: 4px;
            }
            QListWidget::item {
                border-bottom: 1px solid #e0e0e0;
                padding: 1px;
            }
            QListWidget::item:selected {
                background-color: #e9ecef;
            }
        """) # [cite: 494, 495, 496, 497, 498, 499]
        self.layout().addWidget(self.lista_pronosticos)

        btn_recargar = QPushButton("Recargar Pronósticos")
        btn_recargar.clicked.connect(self.cargar_pronosticos)
        self.layout().addWidget(btn_recargar)

        self.cargar_pronosticos() # [cite: 500]
        self.lista_pronosticos.itemDoubleClicked.connect(self.ver_detalle_pronostico)

    def cargar_pronosticos(self):
        self.lista_pronosticos.clear()
        pronosticos_tuplas = cargar_pronosticos("data/historial_jugadores.db")

        if not pronosticos_tuplas:
            item = QListWidgetItem("No hay pronósticos guardados")
            item.setFlags(item.flags() & ~Qt.ItemIsSelectable & ~Qt.ItemIsEnabled) # [cite: 501]
            self.lista_pronosticos.addItem(item)
            return

        for p_tuple in pronosticos_tuplas:
            if len(p_tuple) != 21:
                print(f"Advertencia: Se esperaban 21 campos para el pronóstico, se obtuvieron {len(p_tuple)}. Saltando ítem.") # [cite: 502]
                print(f"Datos problemáticos: {p_tuple}") # [cite: 503]
                continue

            list_item = QListWidgetItem(self.lista_pronosticos)
            item_widget = PronosticoListItemWidget(p_tuple, list_item)

            item_widget.registrar_resultado_signal.connect(self.handle_registrar_resultado) # [cite: 504]
            item_widget.eliminar_pronostico_signal.connect(self.handle_eliminar_pronostico)

            list_item.setSizeHint(item_widget.sizeHint())
            self.lista_pronosticos.addItem(list_item)
            self.lista_pronosticos.setItemWidget(list_item, item_widget)
            list_item.setData(Qt.UserRole, p_tuple) # [cite: 505]

    def handle_registrar_resultado(self, id_pronostico, item_widget_ref):
        jugador1_nombre = item_widget_ref.pronostico_data[2]
        jugador2_nombre = item_widget_ref.pronostico_data[3]

        dialog = RegistrarResultadoDialog(id_pronostico, jugador1_nombre, jugador2_nombre, self)
        if dialog.exec_() == QDialog.Accepted: # [cite: 506]
            data_resultado = dialog.get_data()
            if data_resultado:
                try:
                    # --- LLAMADA REAL A DB_MANAGER ---
                    actualizar_resultado_pronostico("data/historial_jugadores.db",
                                                   id_pronostico,
                                                   data_resultado['resultado'],
                                                   data_resultado['sets'],
                                                   data_resultado['puntos_por_set']) # [cite: 507, 508, 509]
                    QMessageBox.information(self, "Éxito", "Resultado registrado correctamente.")
                    self.cargar_pronosticos() # Recargar para ver cambios con color
                except Exception as e:
                    QMessageBox.critical(self, "Error", f"No se pudo registrar el resultado: {str(e)}")
            else:
                QMessageBox.warning(self, "Advertencia", "No se seleccionó un resultado (Acertado/Fallido).")

    def handle_eliminar_pronostico(self, id_pronostico, list_item_ref): # [cite: 514]
        reply = QMessageBox.question(self, "Confirmar Eliminación",
                                     f"¿Estás seguro de que quieres eliminar el pronóstico ID {id_pronostico}?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No) # [cite: 515]
        if reply == QMessageBox.Yes:
            try:
                # --- LLAMADA REAL A DB_MANAGER ---
                eliminar_pronostico_db("data/historial_jugadores.db", id_pronostico) # [cite: 516]
                QMessageBox.information(self, "Éxito", "Pronóstico eliminado correctamente.")

                # Eliminar de la lista visualmente
                row = self.lista_pronosticos.row(list_item_ref)
                self.lista_pronosticos.takeItem(row) # [cite: 517]
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo eliminar el pronóstico: {str(e)}")

    def ver_detalle_pronostico(self, item):
        pronostico_data_completa = item.data(Qt.UserRole)
        if pronostico_data_completa and len(pronostico_data_completa) == 21:
            dialog = DetallePronosticoDialog(pronostico_data_completa, self)
            dialog.exec_() # [cite: 518]
        else:
            QMessageBox.warning(self, "Error de Datos", "No se pudieron cargar los detalles completos del pronóstico.")

class DetallePronosticoDialog(QDialog):
    def __init__(self, pronostico_data_completo, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Detalle del Pronóstico")
        self.setMinimumSize(800, 600)
        self.setLayout(QVBoxLayout())
        self.layout().setContentsMargins(15, 15, 15, 15) # [cite: 519]

        self.pronostico_data = pronostico_data_completo

        try:
            (id_, fecha, j1, j2, cal1, cal2, prob1, prob2,
            resumen_global_json, killer_instinct_json, rachas_json, torneos_json, h2h_json, common_opponents_json,
            self.ganador_pronosticado, self.odds_j1, self.odds_j2, self.overround,
            self.resultado_registrado, self.sets_registrado, self.puntos_registrado) = self.pronostico_data # [cite: 520]
        except ValueError:
             QMessageBox.critical(self, "Error", "Error al desempaquetar datos del pronóstico para el detalle.")
             self.close()
             return

        self.resumen_global = json.loads(resumen_global_json) if resumen_global_json else {}
        self.killer_instinct = json.loads(killer_instinct_json) if killer_instinct_json else {}
        self.rachas = json.loads(rachas_json) if rachas_json else {}
        self.torneos = json.loads(torneos_json) if torneos_json else {}
        self.h2h = json.loads(h2h_json) if h2h_json else {}
        self.common_opponents = json.loads(common_opponents_json) if common_opponents_json else [] # [cite: 521, 522]

        header_layout = QHBoxLayout()
        header_layout.addWidget(QLabel(f"<b>Pronóstico:</b> {j1} vs {j2}"))
        header_layout.addStretch()
        header_layout.addWidget(QLabel(f"<b>Fecha:</b> {fecha}"))
        self.layout().addLayout(header_layout)

        stats_header = QHBoxLayout() # [cite: 523]

        cal_group = QGroupBox("Calificaciones")
        cal_layout = QVBoxLayout()
        cal_layout.addWidget(QLabel(f"{j1}: {cal1:.2f}" if cal1 is not None else f"{j1}: N/A"))
        cal_layout.addWidget(QLabel(f"{j2}: {cal2:.2f}" if cal2 is not None else f"{j2}: N/A"))
        cal_group.setLayout(cal_layout)
        stats_header.addWidget(cal_group)

        prob_group = QGroupBox("Probabilidades") # [cite: 524]
        prob_layout = QVBoxLayout()
        prob_layout.addWidget(QLabel(f"{j1}: {prob1:.1f}%" if prob1 is not None else f"{j1}: N/A"))
        prob_layout.addWidget(QLabel(f"{j2}: {prob2:.1f}%" if prob2 is not None else f"{j2}: N/A"))
        prob_group.setLayout(prob_layout)
        stats_header.addWidget(prob_group)

        pred_details_group = QGroupBox("Detalles de Predicción")
        pred_details_layout = QVBoxLayout() # [cite: 525]
        pred_details_layout.addWidget(QLabel(f"Ganador Pronosticado: <b>{self.ganador_pronosticado or 'N/A'}</b>"))
        pred_details_layout.addWidget(QLabel(f"Odds {j1}: {self.odds_j1 if self.odds_j1 is not None else 'N/A'}"))
        pred_details_layout.addWidget(QLabel(f"Odds {j2}: {self.odds_j2 if self.odds_j2 is not None else 'N/A'}"))
        pred_details_layout.addWidget(QLabel(f"Overround: {self.overround:.2f}%" if self.overround is not None else "N/A"))
        pred_details_group.setLayout(pred_details_layout)
        stats_header.addWidget(pred_details_group)

        self.layout().addLayout(stats_header)

        if self.resultado_registrado: # [cite: 526]
            res_group = QGroupBox("Resultado Registrado del Partido")
            res_layout = QVBoxLayout()
            res_layout.addWidget(QLabel(f"Pronóstico: <b>{self.resultado_registrado}</b>"))
            res_layout.addWidget(QLabel(f"Sets: {self.sets_registrado or 'N/A'}"))
            res_layout.addWidget(QLabel(f"Puntos por Set: {self.puntos_registrado or 'N/A'}"))
            res_group.setLayout(res_layout) # [cite: 527]
            self.layout().addWidget(res_group)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll_layout = QVBoxLayout(content)

        self.agregar_seccion(scroll_layout, "Resumen Global", self.resumen_global, j1, j2)
        self.agregar_seccion(scroll_layout, "Killer Instinct", self.killer_instinct, j1, j2) # [cite: 528]
        self.agregar_seccion(scroll_layout, "Rachas", self.rachas, j1, j2)
        self.agregar_seccion(scroll_layout, "Torneos", self.torneos, j1, j2)
        self.agregar_seccion(scroll_layout, "Enfrentamientos Directos", self.h2h)
        self.agregar_seccion_rivales_comunes(scroll_layout, "Rivales Comunes", self.common_opponents, j1, j2)

        scroll.setWidget(content)
        self.layout().addWidget(scroll)

        btn_compartir = QPushButton("Compartir Pronóstico")
        btn_compartir.setStyleSheet("background-color: #4CAF50; color: white; padding: 8px;")
        btn_compartir.clicked.connect(self.generar_archivo_pronostico) # [cite: 529]
        self.layout().addWidget(btn_compartir, alignment=Qt.AlignRight)

    def agregar_seccion(self, layout, titulo, datos, j1="", j2=""):
        if not datos: return
        section = QGroupBox(titulo)
        section_layout = QVBoxLayout()
        if j1 and j2 and isinstance(datos, dict) and (j1 in datos or j2 in datos):
            table_layout = QHBoxLayout() # [cite: 530]
            j1_group = QGroupBox(j1); j1_layout = QVBoxLayout(); j1_group.setLayout(j1_layout)
            j2_group = QGroupBox(j2); j2_layout = QVBoxLayout(); j2_group.setLayout(j2_layout)
            for key, value in datos.get(j1, {}).items():
                if isinstance(value, dict):
                    for k, v in value.items(): j1_layout.addWidget(QLabel(f"{k}: {v}")) # [cite: 531]
                else: j1_layout.addWidget(QLabel(f"{key}: {value}"))
            for key, value in datos.get(j2, {}).items():
                if isinstance(value, dict):
                    for k, v in value.items(): j2_layout.addWidget(QLabel(f"{k}: {v}"))
                else: j2_layout.addWidget(QLabel(f"{key}: {value}")) # [cite: 532]
            table_layout.addWidget(j1_group); table_layout.addWidget(j2_group) # [cite: 533]
            section_layout.addLayout(table_layout)
        elif isinstance(datos, dict):
            for key, value in datos.items():
                if isinstance(value, dict):
                    for k, v in value.items(): section_layout.addWidget(QLabel(f"{k}: {v}"))
                else: section_layout.addWidget(QLabel(f"{key}: {value}")) # [cite: 534]
        elif isinstance(datos, list):
             for item in datos: section_layout.addWidget(QLabel(str(item)))
        else:
            section_layout.addWidget(QLabel(str(datos)))
        section.setLayout(section_layout); layout.addWidget(section) # [cite: 535]

    def agregar_seccion_rivales_comunes(self, layout, titulo, datos, j1, j2):
        if not datos: return
        section = QGroupBox(titulo)
        section_layout = QVBoxLayout()
        header = QHBoxLayout()
        header.addWidget(QLabel("<b>Rival</b>"), 2)
        header.addWidget(QLabel(f"<b>{j1} vs Rival</b>"), 1)
        header.addWidget(QLabel(f"<b>{j2} vs Rival</b>"), 1)
        section_layout.addLayout(header)
        for rival_info in datos: # [cite: 536]
            row = QHBoxLayout()
            row.addWidget(QLabel(rival_info.get('rival', '')), 2)
            wr1_val = rival_info.get('wr_j1')
            wr2_val = rival_info.get('wr_j2')
            row.addWidget(QLabel(f"{wr1_val*100:.1f}%" if wr1_val is not None else "N/A"), 1) # [cite: 537]
            row.addWidget(QLabel(f"{wr2_val*100:.1f}%" if wr2_val is not None else "N/A"), 1)
            section_layout.addLayout(row)
        section.setLayout(section_layout); layout.addWidget(section) # [cite: 538]

    def generar_archivo_pronostico(self):
        (id_, fecha, j1, j2, cal1, cal2, prob1, prob2,
        _, _, _, _, _, _,
        gan_pred, o1, o2, ovr,
        res_reg, sets_reg, pts_reg) = self.pronostico_data

        contenido = "=== PRONÓSTICO DE PARTIDO ===\n\n"
        contenido += f"Jugador 1: {j1}\n"
        contenido += f"Jugador 2: {j2}\n"
        contenido += f"Fecha del pronóstico: {fecha}\n\n" # [cite: 539]

        contenido += "--- CALIFICACIONES ---\n"
        contenido += f"{j1}: {cal1:.2f}\n"
        contenido += f"{j2}: {cal2:.2f}\n\n"

        contenido += "--- PROBABILIDADES ---\n" # [cite: 540]
        contenido += f"{j1}: {prob1:.1f}%\n"
        contenido += f"{j2}: {prob2:.1f}%\n\n" # [cite: 541]

        contenido += "--- DETALLES DE PREDICCIÓN ---\n"
        contenido += f"Ganador Pronosticado: {self.ganador_pronosticado or 'N/A'}\n"
        contenido += f"Odds {j1}: {self.odds_j1 if self.odds_j1 is not None else 'N/A'}\n"
        contenido += f"Odds {j2}: {self.odds_j2 if self.odds_j2 is not None else 'N/A'}\n"
        contenido += f"Overround: {self.overround:.2f}%" if self.overround is not None else "N/A"
        contenido += "\n\n"

        if self.resultado_registrado:
            contenido += "--- RESULTADO REGISTRADO DEL PARTIDO ---\n"
            contenido += f"Pronóstico: {self.resultado_registrado}\n"
            contenido += f"Sets: {self.sets_registrado or 'N/A'}\n"
            contenido += f"Puntos por Set: {self.puntos_registrado or 'N/A'}\n\n" # [cite: 542]

        def format_section(title, data_dict, is_comparative=False, p1_name=j1, p2_name=j2):
            if not data_dict: return ""
            section_str = f"--- {title.upper()} ---\n"
            if is_comparative and p1_name in data_dict and p2_name in data_dict:
                section_str += f"[{p1_name}]\n"
                for key, value in data_dict[p1_name].items(): section_str += f"  {key}: {value}\n" # [cite: 543]
                section_str += f"\n[{p2_name}]\n"
                for key, value in data_dict[p2_name].items(): section_str += f"  {key}: {value}\n" # [cite: 544]
            elif isinstance(data_dict, dict):
                 for key, value in data_dict.items(): section_str += f"{key}: {value}\n"
            else:
                section_str += f"{str(data_dict)}\n"
            return section_str + "\n"

        contenido += format_section("RESUMEN GLOBAL", self.resumen_global, True)
        contenido += format_section("KILLER INSTINCT", self.killer_instinct, True)
        contenido += format_section("RACHAS", self.rachas, True) # [cite: 545]
        contenido += format_section("TORNEOS", self.torneos, True)
        contenido += format_section("ENFRENTAMIENTOS DIRECTOS", self.h2h)

        if self.common_opponents:
            contenido += "--- RIVALES COMUNES ---\n"
            contenido += f"Rival\t\t{j1} WR%\t{j2} WR%\n"
            for rival in self.common_opponents: # [cite: 546]
                wr_j1_val = rival.get('wr_j1')
                wr_j2_val = rival.get('wr_j2')
                wr_j1_str = f"{wr_j1_val*100:.1f}%" if wr_j1_val is not None else "N/A"
                wr_j2_str = f"{wr_j2_val*100:.1f}%" if wr_j2_val is not None else "N/A"
                contenido += f"{rival.get('rival', '')}\t\t{wr_j1_str}\t{wr_j2_str}\n" # [cite: 547]
        contenido += "\n"

        file_path, _ = QFileDialog.getSaveFileName(self, "Guardar Pronóstico", f"pronostico_{j1}_vs_{j2}.txt", "Text Files (*.txt)")
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f: f.write(contenido)
                QMessageBox.information(self, "Éxito", "Pronóstico exportado correctamente") # [cite: 548]
            except Exception as e: QMessageBox.critical(self, "Error", f"No se pudo guardar el archivo: {str(e)}")