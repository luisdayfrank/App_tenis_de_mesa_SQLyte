class DetallePronosticoDialog(QDialog):
    def __init__(self, pronostico_data, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Detalle del Pronóstico")
        self.setMinimumWidth(900)
        self.setLayout(QVBoxLayout())
        
        # Extraer datos
        self.pronostico_data = pronostico_data
        id_, fecha, j1, j2, cal1, cal2, prob1, prob2, resumen_global, killer_instinct, rachas, torneos, h2h, common_opponents = pronostico_data
        
        # Convertir JSON strings a diccionarios
        resumen_global = json.loads(resumen_global) if resumen_global else {}
        killer_instinct = json.loads(killer_instinct) if killer_instinct else {}
        rachas = json.loads(rachas) if rachas else {}
        torneos = json.loads(torneos) if torneos else {}
        h2h = json.loads(h2h) if h2h else {}
        common_opponents = json.loads(common_opponents) if common_opponents else []
        
        # Cabecera con información básica
        header = QHBoxLayout()
        header.addWidget(QLabel(f"<b>{j1}</b> vs <b>{j2}</b>"))
        header.addWidget(QLabel(f"Fecha: {fecha}"))
        self.layout().addLayout(header)
        
        # Calificaciones y probabilidades
        cal_prob_layout = QHBoxLayout()
        
        cal_container = QGroupBox("Calificaciones")
        cal_layout = QVBoxLayout()
        cal_layout.addWidget(QLabel(f"{j1}: {cal1:.2f}"))
        cal_layout.addWidget(QLabel(f"{j2}: {cal2:.2f}"))
        cal_container.setLayout(cal_layout)
        cal_prob_layout.addWidget(cal_container)
        
        prob_container = QGroupBox("Probabilidades")
        prob_layout = QVBoxLayout()
        prob_layout.addWidget(QLabel(f"{j1}: {prob1:.1f}%"))
        prob_layout.addWidget(QLabel(f"{j2}: {prob2:.1f}%"))
        prob_container.setLayout(prob_layout)
        cal_prob_layout.addWidget(prob_container)
        
        self.layout().addLayout(cal_prob_layout)
        
        # Área de desplazamiento para el resto de estadísticas
        scroll = QScrollArea()
        content = QWidget()
        layout = QVBoxLayout(content)
        
        # Función para crear secciones de estadísticas
        def add_section(title, data):
            if not data: return
            section = QGroupBox(title)
            section_layout = QVBoxLayout()
            
            for key, value in data.items():
                if isinstance(value, dict):
                    # Para datos anidados
                    subsection = QGroupBox(key)
                    sub_layout = QVBoxLayout()
                    for k, v in value.items():
                        sub_layout.addWidget(QLabel(f"{k}: {v}"))
                    subsection.setLayout(sub_layout)
                    section_layout.addWidget(subsection)
                else:
                    section_layout.addWidget(QLabel(f"{key}: {value}"))
            
            section.setLayout(section_layout)
            layout.addWidget(section)
        
        # Añadir todas las secciones
        add_section("Resumen Global", resumen_global)
        add_section("Killer Instinct", killer_instinct)
        add_section("Rachas", rachas)
        add_section("Torneos", torneos)
        add_section("Enfrentamientos Directos", h2h)
        
        # Rivales comunes (estructura especial)
        if common_opponents:
            section = QGroupBox("Rivales Comunes")
            section_layout = QVBoxLayout()
            
            for rival in common_opponents:
                rival_layout = QHBoxLayout()
                rival_layout.addWidget(QLabel(rival['rival']))
                rival_layout.addWidget(QLabel(f"{j1}: {rival['wr_j1']*100:.1f}%"))
                rival_layout.addWidget(QLabel(f"{j2}: {rival['wr_j2']*100:.1f}%"))
                section_layout.addLayout(rival_layout)
            
            section.setLayout(section_layout)
            layout.addWidget(section)
        
        scroll.setWidget(content)
        self.layout().addWidget(scroll)
        
        # Botón para compartir
        btn_compartir = QPushButton("Compartir Pronóstico")
        btn_compartir.clicked.connect(self.generar_archivo_pronostico)
        self.layout().addWidget(btn_compartir)
    
    def generar_archivo_pronostico(self):
        # Obtener los datos
        id_, fecha, j1, j2, cal1, cal2, prob1, prob2, resumen_global, killer_instinct, rachas, torneos, h2h, common_opponents = self.pronostico_data
        
        # Convertir JSON strings a diccionarios
        resumen_global = json.loads(resumen_global) if resumen_global else {}
        killer_instinct = json.loads(killer_instinct) if killer_instinct else {}
        rachas = json.loads(rachas) if rachas else {}
        torneos = json.loads(torneos) if torneos else {}
        h2h = json.loads(h2h) if h2h else {}
        common_opponents = json.loads(common_opponents) if common_opponents else []
        
        # Crear contenido de texto
        contenido = f"Pronóstico: {j1} vs {j2}\n"
        contenido += f"Fecha: {fecha}\n\n"
        contenido += f"Calificación {j1}: {cal1:.2f}\n"
        contenido += f"Calificación {j2}: {cal2:.2f}\n"
        contenido += f"Probabilidad {j1}: {prob1:.1f}%\n"
        contenido += f"Probabilidad {j2}: {prob2:.1f}%\n\n"
        
        # Añadir cada sección
        contenido += self._formatear_seccion("Resumen Global", resumen_global)
        contenido += self._formatear_seccion("Killer Instinct", killer_instinct)
        contenido += self._formatear_seccion("Rachas", rachas)
        contenido += self._formatear_seccion("Torneos", torneos)
        contenido += self._formatear_seccion("Enfrentamientos Directos", h2h)
        contenido += self._formatear_seccion("Rivales Comunes", common_opponents)
        
        # Guardar en archivo
        file_path, _ = QFileDialog.getSaveFileName(self, "Guardar Pronóstico", "", "Text Files (*.txt)")
        if file_path:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(contenido)
    
    def _formatear_seccion(self, titulo, data):
        if not data: return ""
        seccion = f"===== {titulo} =====\n"
        
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    for k, v in item.items():
                        seccion += f"  - {k}: {v}\n"
                else:
                    seccion += f"  - {item}\n"
        elif isinstance(data, dict):
            for key, value in data.items():
                if isinstance(value, dict):
                    seccion += f"{key}:\n"
                    for k, v in value.items():
                        seccion += f"  - {k}: {v}\n"
                else:
                    seccion += f"{key}: {value}\n"
        
        return seccion + "\n"