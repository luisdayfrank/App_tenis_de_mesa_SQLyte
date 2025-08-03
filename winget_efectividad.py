import sys
import json
import pandas as pd
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QGroupBox, QTableWidget, QTableWidgetItem, QMessageBox, QApplication,
    QHeaderView, QSizePolicy # Añadido QSizePolicy
)
from PyQt5.QtCore import Qt

# Importaciones de los módulos de análisis (asumiendo que están en el mismo directorio o PYTHONPATH)
# Asegúrate de que los nombres de archivo coincidan con los que tienes
from Análisis_Efectividad_Overround import analizar_favorito_odds_vs_overround, cargar_partidos as cargar_pronosticos_overround
from analisis_resumen_global import analizar_efectividad_resumen_global_v2, cargar_pronosticos as cargar_pronosticos_resumen
from analisis_killer_instinct import analizar_killer_instinct_effectiveness, cargar_pronosticos as cargar_pronosticos_ki
from analisis_torneos_efectividad import analizar_torneos_effectiveness, cargar_pronosticos as cargar_pronosticos_torneos
from analisis_oponentes import analizar_rivalidad_effectiveness, cargar_pronosticos as cargar_pronosticos_oponentes

# Importaciones de db_manager para guardar
from db_manager import guardar_resultados_analisis_efectividad, DB_NAME, cargar_pronosticos

class DashboardAnalisisWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Dashboard de Análisis de Efectividad")
        self.main_layout = QVBoxLayout(self)
        # No alinear al top para permitir que el scroll funcione correctamente si el contenido es más pequeño
        # self.main_layout.setAlignment(Qt.AlignTop)

        # --- Contenedor de Botones ---
        button_layout = QHBoxLayout()
        self.btn_actualizar_analisis = QPushButton("🔄 Actualizar Análisis")
        self.btn_actualizar_analisis.clicked.connect(self.ejecutar_todos_los_analisis)
        button_layout.addWidget(self.btn_actualizar_analisis)

        self.btn_guardar_analisis = QPushButton("💾 Guardar Análisis Actual")
        self.btn_guardar_analisis.clicked.connect(self.guardar_analisis_actual)
        self.btn_guardar_analisis.setEnabled(False)
        button_layout.addWidget(self.btn_guardar_analisis)
        self.main_layout.addLayout(button_layout)

        # --- Scroll Area para las Fichas de Análisis ---
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True) # Muy importante
        self.scroll_content_widget = QWidget() # Un widget contenedor para el layout de las fichas
        self.fichas_layout = QVBoxLayout(self.scroll_content_widget) # Layout para el contenido del scroll
        self.fichas_layout.setAlignment(Qt.AlignTop) # Alinear las fichas al tope dentro del scroll
        self.scroll_area.setWidget(self.scroll_content_widget) # Establecer el widget contenedor en el scroll area
        self.main_layout.addWidget(self.scroll_area)

        self.analysis_dataframes = {}
        self.pronosticos_generales_count = 0

        self.modulos_config = [
            {'key': 'overround', 'title': 'Análisis Efectividad Overround', 'func': analizar_favorito_odds_vs_overround, 'params': {'overround_step': 0.05}}, # 
            {'key': 'resumen_global', 'title': 'Análisis Efectividad Resumen Global', 'func': analizar_efectividad_resumen_global_v2, 'params': {}},
            {'key': 'killer_instinct', 'title': 'Análisis Efectividad Killer Instinct', 'func': analizar_killer_instinct_effectiveness, 'params': {}},
            {'key': 'torneos', 'title': 'Análisis Efectividad Torneos', 'func': analizar_torneos_effectiveness, 'params': {}},
            {'key': 'oponentes', 'title': 'Análisis Efectividad Oponentes (Riv/H2H)', 'func': analizar_rivalidad_effectiveness, 'params': {}}
        ]

        self._inicializar_fichas_vacias()

    def _inicializar_fichas_vacias(self):
        for config in self.modulos_config:
            group_box = QGroupBox(config['title'])
            layout_group = QVBoxLayout() # Layout interno del GroupBox
            table_widget = QTableWidget()
            table_widget.setAlternatingRowColors(True)
            table_widget.setEditTriggers(QTableWidget.NoEditTriggers)
            
            # Para que la tabla se expanda y muestre todo su contenido:
            table_widget.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            table_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            table_widget.setSizePolicy(QSizePolicy.MinimumExpanding, QSizePolicy.MinimumExpanding) # Para que crezca con el contenido
            
            # Ajuste de las cabeceras
            table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            # table_widget.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents) # Ajustar altura de filas al contenido

            layout_group.addWidget(table_widget)
            group_box.setLayout(layout_group)
            self.fichas_layout.addWidget(group_box) # Añadir al layout del scroll_content_widget
            
            setattr(self, f"table_{config['key']}", table_widget)
            setattr(self, f"group_{config['key']}", group_box)

    def _mostrar_df_en_tabla(self, table_widget, df):
        if df is None or df.empty:
            table_widget.setRowCount(0)
            table_widget.setColumnCount(0)
            # Actualizar el tamaño mínimo de la tabla para que no ocupe mucho si está vacía
            table_widget.setMinimumHeight(50) # Un alto mínimo pequeño
            table_widget.updateGeometry() # Importante para recalcular el tamaño
            return

        table_widget.setRowCount(df.shape[0])
        table_widget.setColumnCount(df.shape[1])
        table_widget.setHorizontalHeaderLabels(df.columns)

        for i in range(df.shape[0]):
            for j in range(df.shape[1]):
                item_data = str(df.iloc[i, j])
                item = QTableWidgetItem(item_data)
                table_widget.setItem(i, j, item)
        
        # Ajustar el tamaño de la tabla a su contenido
        table_widget.resizeColumnsToContents()
        table_widget.resizeRowsToContents()

        # Calcular y establecer la altura mínima necesaria para la tabla
        # Esto es crucial para que el QScrollArea funcione bien
        height = table_widget.horizontalHeader().height()
        for i in range(df.shape[0]):
            height += table_widget.rowHeight(i)
        # Añadir un pequeño margen
        height += 5 
        table_widget.setMinimumHeight(height)
        table_widget.setMaximumHeight(height + 10) # Evitar que crezca indefinidamente si hay pocos datos
                                                # O mejor, dejar que crezca con el contenido
        # table_widget.setFixedHeight(height) # Podría ser una opción si quieres tamaño exacto

        table_widget.updateGeometry() # Indicar a Qt que el tamaño ha cambiado


    def ejecutar_todos_los_analisis(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.btn_guardar_analisis.setEnabled(False)
        self.analysis_dataframes = {}

        try:
            pronosticos_db = cargar_pronosticos(DB_NAME)
            self.pronosticos_generales_count = len(pronosticos_db) if pronosticos_db else 0
            print(f"Total de pronósticos en la base de datos para el análisis: {self.pronosticos_generales_count}")

            for config in self.modulos_config:
                print(f"Ejecutando análisis: {config['title']}...")
                df_analisis = None # Inicializar
                try:
                    # Pasar db_path explícitamente
                    df_analisis = config['func'](db_path=DB_NAME, **config['params'])
                    self.analysis_dataframes[config['key']] = df_analisis
                    table_widget = getattr(self, f"table_{config['key']}")
                    self._mostrar_df_en_tabla(table_widget, df_analisis)
                    print(f"Análisis '{config['title']}' completado. Filas: {len(df_analisis) if df_analisis is not None else 0}")
                except Exception as e:
                    print(f"Error ejecutando análisis '{config['title']}': {e}")
                    QMessageBox.warning(self, "Error de Análisis", f"No se pudo completar el análisis '{config['title']}':\n{str(e)}")
                    self.analysis_dataframes[config['key']] = pd.DataFrame()
                    table_widget = getattr(self, f"table_{config['key']}")
                    self._mostrar_df_en_tabla(table_widget, pd.DataFrame())
            
            # Asegurarse de que el widget contenedor se redimensiona después de poblar tablas
            self.scroll_content_widget.adjustSize()


            if any(df is not None and not df.empty for df in self.analysis_dataframes.values()):
                self.btn_guardar_analisis.setEnabled(True)
            else:
                QMessageBox.information(self, "Análisis Vacío", "Todos los análisis resultaron en datos vacíos. No se puede guardar.")

        except Exception as e:
            QMessageBox.critical(self, "Error General", f"Ocurrió un error al ejecutar los análisis: {e}")
        finally:
            QApplication.restoreOverrideCursor()

    def guardar_analisis_actual(self):
        if not self.analysis_dataframes or not self.btn_guardar_analisis.isEnabled():
            QMessageBox.warning(self, "Sin Datos", "No hay datos de análisis para guardar o los datos están vacíos.")
            return

        reply = QMessageBox.question(self, "Confirmar Guardado",
                                     "¿Deseas guardar los resultados del análisis actual en la base de datos?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            try:
                guardar_resultados_analisis_efectividad(
                    db_path=DB_NAME,
                    pronosticos_count=self.pronosticos_generales_count,
                    overround_df=self.analysis_dataframes.get('overround'),
                    resumen_df=self.analysis_dataframes.get('resumen_global'),
                    ki_df=self.analysis_dataframes.get('killer_instinct'),
                    torneos_df=self.analysis_dataframes.get('torneos'),
                    oponentes_df=self.analysis_dataframes.get('oponentes')
                )
                QMessageBox.information(self, "Éxito", "Los resultados del análisis han sido guardados.")
            except Exception as e:
                QMessageBox.critical(self, "Error al Guardar", f"No se pudieron guardar los resultados: {e}")

if __name__ == '__main__':
    app = QApplication(sys.argv)
    
    # Llamar a init_db() de db_manager para asegurar que todas las tablas, incluida la nueva, existan
    from db_manager import init_db 
    # Asumo que tu db_manager.py tiene una función init_db que llama a crear_tabla_analisis_efectividad
    # Si no, tendrías que llamar explícitamente a:
    # conn = sqlite3.connect(DB_NAME)
    # crear_tabla_analisis_efectividad(conn)
    # conn.close()
    # O mejor, modificar init_db en db_manager.py para que la cree.
    # Por ahora, para probar, podemos llamarla aquí si init_db no lo hace.
    # from db_manager import crear_tabla_analisis_efectividad # Necesitaría conn
    # conn_temp = sqlite3.connect(DB_NAME)
    # crear_tabla_analisis_efectividad(conn_temp)
    # conn_temp.close()
    # Para que la prueba funcione, necesitas haber modificado db_manager.py como se indicó
    # para que init_db() cree la tabla 'analisis_efectividad_guardado'.
    # O bien, que crear_tabla_analisis_efectividad() se llame cuando se conecta a la DB.
    init_db() # Llama a esto si has modificado tu init_db en db_manager.py


    main_window = QWidget()
    main_window.setWindowTitle("Panel Principal de Análisis")
    main_window.setGeometry(50, 50, 1000, 700) # Ajustado para mejor visualización inicial
    layout = QVBoxLayout(main_window)
    dashboard = DashboardAnalisisWidget()
    layout.addWidget(dashboard)
    main_window.show()

    # Opcional: Ejecutar análisis al inicio
    # dashboard.ejecutar_todos_los_analisis()


    sys.exit(app.exec_())