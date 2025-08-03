from PyQt5.QtWidgets import QDialog, QVBoxLayout, QGroupBox, QRadioButton, QGridLayout, QLabel, QLineEdit, QDialogButtonBox, QFormLayout, QComboBox

from PyQt5.QtCore import Qt


class PronosticoDialog(QDialog):
    def __init__(self, jugador1_nombre, jugador2_nombre, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Detalles del Pronóstico")
        self.jugador1_nombre = jugador1_nombre
        self.jugador2_nombre = jugador2_nombre

        self.selected_winner = None
        self.odds1 = None
        self.odds2 = None
        self.overround_value = None

        layout = QVBoxLayout(self)

        # Selección de ganador
        group_winner = QGroupBox("Seleccionar Ganador del Pronóstico")
        winner_layout = QVBoxLayout()
        self.rb_jugador1 = QRadioButton(self._elide_text(jugador1_nombre, 25))
        self.rb_jugador2 = QRadioButton(self._elide_text(jugador2_nombre, 25))
        self.rb_jugador1.setChecked(True) # Por defecto seleccionamos al jugador 1
        self.selected_winner = self.jugador1_nombre # Inicializar
        self.rb_jugador1.toggled.connect(lambda: self._set_winner(self.jugador1_nombre, self.rb_jugador1.isChecked()))
        self.rb_jugador2.toggled.connect(lambda: self._set_winner(self.jugador2_nombre, self.rb_jugador2.isChecked()))

        winner_layout.addWidget(self.rb_jugador1)
        winner_layout.addWidget(self.rb_jugador2)
        group_winner.setLayout(winner_layout)
        layout.addWidget(group_winner)

        # Odds y OverRound
        group_odds = QGroupBox("Odds y OverRound")
        odds_layout = QGridLayout() # Usaremos QGridLayout para una mejor alineación

        # Encabezados
        odds_layout.addWidget(QLabel("<b>Jugador</b>"), 0, 0)
        odds_layout.addWidget(QLabel("<b>Odds</b>"), 0, 1, Qt.AlignCenter)
        odds_layout.addWidget(QLabel("<b>OverRound</b>"), 0, 2, Qt.AlignCenter)

        # Jugador 1
        self.lbl_j1_name = QLabel(self._elide_text(jugador1_nombre, 15))
        self.odds_j1_edit = QLineEdit()
        self.odds_j1_edit.setPlaceholderText("Ej: 1,50")
        self.odds_j1_edit.textChanged.connect(self._calculate_overround)
        odds_layout.addWidget(self.lbl_j1_name, 1, 0)
        odds_layout.addWidget(self.odds_j1_edit, 1, 1)

        # Jugador 2
        self.lbl_j2_name = QLabel(self._elide_text(jugador2_nombre, 15))
        self.odds_j2_edit = QLineEdit()
        self.odds_j2_edit.setPlaceholderText("Ej: 2,50")
        self.odds_j2_edit.textChanged.connect(self._calculate_overround)
        odds_layout.addWidget(self.lbl_j2_name, 2, 0)
        odds_layout.addWidget(self.odds_j2_edit, 2, 1)

        # OverRound Display (ocupa 2 filas para centrarse verticalmente)
        self.overround_display = QLabel("N/A")
        self.overround_display.setAlignment(Qt.AlignCenter)
        self.overround_display.setStyleSheet("font-weight: bold;")
        odds_layout.addWidget(self.overround_display, 1, 2, 2, 1, Qt.AlignCenter) # Span 2 rows, 1 column

        group_odds.setLayout(odds_layout)
        layout.addWidget(group_odds)

        # Botones
        self.button_box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        # Deshabilitar el botón de guardar inicialmente hasta que los odds sean válidos
        self.button_box.button(QDialogButtonBox.Save).setEnabled(False)
        layout.addWidget(self.button_box)

        self.resize(350, 250) # Tamaño inicial del diálogo

    def _elide_text(self, text, max_chars=30): # [cite: 93]
        text = str(text) # [cite: 93]
        if len(text) > max_chars: # [cite: 93]
            return text[:max_chars-2] + "…" # [cite: 93]
        return text # [cite: 93]

    def _set_winner(self, nombre_jugador, checked):
        if checked:
            self.selected_winner = nombre_jugador

    def _parse_odds(self, text_odds):
        try:
            # Reemplazar coma por punto para la conversión a float
            return float(text_odds.replace(",", "."))
        except ValueError:
            return None

    def _calculate_overround(self):
        odds1_str = self.odds_j1_edit.text()
        odds2_str = self.odds_j2_edit.text()

        self.odds1 = self._parse_odds(odds1_str)
        self.odds2 = self._parse_odds(odds2_str)

        save_button = self.button_box.button(QDialogButtonBox.Save)

        if self.odds1 is not None and self.odds1 > 0 and \
           self.odds2 is not None and self.odds2 > 0:
            try:
                self.overround_value = (100 / self.odds1 + 100 / self.odds2) - 100
                self.overround_display.setText(f"{self.overround_value:.2f}%".replace(".", ","))
                save_button.setEnabled(True) # Habilitar botón si los odds son válidos
            except ZeroDivisionError:
                self.overround_display.setText("Error")
                self.overround_value = None
                save_button.setEnabled(False)
        else:
            self.overround_display.setText("N/A")
            self.overround_value = None
            save_button.setEnabled(False) # Deshabilitar si los odds no son válidos

    def get_data(self):
        # Asegurarse de que los odds finales son los que están en los QLineEdit
        # Esto es por si el usuario los cambia y no se dispara el textChanged final.
        # Aunque _calculate_overround ya los actualiza.
        self.odds1 = self._parse_odds(self.odds_j1_edit.text())
        self.odds2 = self._parse_odds(self.odds_j2_edit.text())
        # Re-calcular por si acaso, aunque _calculate_overround lo hace
        if self.odds1 and self.odds2 and self.odds1 > 0 and self.odds2 > 0 :
             self.overround_value = (100 / self.odds1 + 100 / self.odds2) - 100
        else:
            self.overround_value = None

        return {
            "ganador_pronosticado": self.selected_winner,
            "odds_jugador1": self.odds1,
            "odds_jugador2": self.odds2,
            "overround": self.overround_value
        }
    
class RegistrarResultadoDialog(QDialog):
    def __init__(self, pronostico_id, jugador1_nombre, jugador2_nombre, parent=None):
        super().__init__(parent)
        self.pronostico_id = pronostico_id
        self.setWindowTitle(f"Registrar Resultado para ID: {pronostico_id}")

        layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        self.resultado_combo = QComboBox()
        self.resultado_combo.addItems(["", "Acertado", "Fallido"]) # Opción vacía para no seleccionar por defecto

        self.sets_edit = QLineEdit()
        self.sets_edit.setPlaceholderText(f"Ej: 3:1 ({jugador1_nombre} vs {jugador2_nombre})")

        self.puntos_edit = QLineEdit()
        self.puntos_edit.setPlaceholderText("Ej: 11-8, 9-11, 11-5, 11-7")

        form_layout.addRow("Resultado Pronóstico:", self.resultado_combo)
        form_layout.addRow("Sets (Jugador1:Jugador2):", self.sets_edit)
        form_layout.addRow("Puntos por Set (J1-J2):", self.puntos_edit)
        
        layout.addLayout(form_layout)

        self.button_box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        layout.addWidget(self.button_box)

    def get_data(self):
        resultado = self.resultado_combo.currentText()
        if not resultado: # Si es la opción vacía
            return None 
        return {
            "resultado": resultado,
            "sets": self.sets_edit.text(),
            "puntos_por_set": self.puntos_edit.text()
        }