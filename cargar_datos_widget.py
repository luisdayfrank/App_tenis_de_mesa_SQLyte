from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QFileDialog, QMessageBox, QListWidget
from PyQt5.QtCore import Qt
# Importar las nuevas funciones de file_parser
from file_parser import detectar_formato, parsear_excel_organizado, parse_excel_historial
# Importar las nuevas funciones de db_manager
from db_manager import actualizar_historial_sin_duplicados_sqlite, init_db, actualizar_nombres_faltantes_sqlite

class CargarDatosWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setLayout(QVBoxLayout())
        self.layout().setAlignment(Qt.AlignTop)

        self.info_label = QLabel("Cargue un archivo Excel con historiales de jugadores.\nEl sistema detectará automáticamente el formato del archivo.")
        self.layout().addWidget(self.info_label)

        self.btn_cargar = QPushButton("Seleccionar archivo Excel")
        self.btn_cargar.clicked.connect(self.cargar_archivo)
        self.layout().addWidget(self.btn_cargar)

        self.result_label = QLabel("")
        self.layout().addWidget(self.result_label)

        self.lista_jugadores = QListWidget()
        self.layout().addWidget(self.lista_jugadores)
        
        # Asegurar que la base de datos se inicialice al crear el widget
        init_db()

    def cargar_archivo(self):
        path, _ = QFileDialog.getOpenFileName(self, "Seleccionar archivo Excel", "", "Archivos Excel (*.xlsx *.xls)")
        if not path:
            return

        historiales = {}
        formato_detectado = ""
        try:
            # 1. Detectar el formato del archivo
            formato = detectar_formato(path)
            
            # 2. Parsear según el formato detectado
            if formato == 'organizado':
                formato_detectado = "Organizado (columnas de BD)"
                historiales = parsear_excel_organizado(path)
            else: # 'no_organizado'
                formato_detectado = "No Organizado (reporte)"
                historiales = parse_excel_historial(path)

            if not historiales:
                self.result_label.setText("No se encontraron datos de jugadores válidos en el archivo.")
                return

        except Exception as e:
            QMessageBox.critical(self, "Error de Procesamiento", f"Ocurrió un error procesando el archivo Excel:\n{e}")
            return

        try:
            # 3. Actualizar la base de datos, evitando duplicados
            nuevos_agregados, duplicados = actualizar_historial_sin_duplicados_sqlite(historiales)
            
            # 4. (NUEVO) Rellenar nombres completos en registros antiguos
            nombres_actualizados = actualizar_nombres_faltantes_sqlite()

            # 5. Mostrar un informe detallado al usuario
            self.lista_jugadores.clear()
            total_partidos_procesados = 0
            for jugador, partidos in historiales.items():
                self.lista_jugadores.addItem(f"{jugador}: {len(partidos)} partidos encontrados en el archivo")
                total_partidos_procesados += len(partidos)

            nombre_archivo = path.split('/')[-1]
            summary_message = (
                f"✅ Proceso completado para '{nombre_archivo}'\n\n"
                f"ℹ️ Formato detectado: {formato_detectado}\n"
                f"👤 Jugadores procesados: {len(historiales)}\n"
                f"🗂️ Total de partidos en archivo: {total_partidos_procesados}\n\n"
                f"--- Resultados de la Base de Datos ---\n"
                f"➕ {nuevos_agregados} partidos nuevos fueron agregados.\n"
                f"🔄 {duplicados} partidos ya existían (duplicados omitidos).\n"
                f"✍️ {nombres_actualizados} registros antiguos fueron actualizados con el nombre completo."
            )
            
            self.result_label.setText(f"Jugadores: {len(historiales)}. Nuevos: {nuevos_agregados}. Duplicados: {duplicados}. Nombres actualizados: {nombres_actualizados}.")
            QMessageBox.information(self, "Proceso Completado", summary_message)

        except Exception as e:
            QMessageBox.critical(self, "Error de Base de Datos", f"Ocurrió un error actualizando la base de datos:\n{e}")
