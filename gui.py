from audio_player import AudioPlayer
from exporter import VideoExporter
from export_dialog import ExportDialog
import json
import sys
import time
import math
import cv2

from pathlib import Path

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QFileDialog,
    QSlider,
    QCheckBox,
    QComboBox,
    QStackedWidget,
    QFrame,
    QSplitter,
    QScrollArea,
    QSizePolicy, QProgressDialog, QMessageBox, QLineEdit, QInputDialog
)

from PySide6.QtCore import Qt, QTimer, QEvent, QSettings

from PySide6.QtGui import (
    QPixmap,
    QSurfaceFormat,
    QShortcut,
    QKeySequence
)

from ascii_styles import DEFAULT_CUSTOM, STYLE_LABELS
from renderer import ASCIIRenderer
from gpu_renderer import GPUASCIIRenderer


class VideoToASCII(QMainWindow):
    def toggle_mute(self, muted):

        self.audio.set_muted(muted)

        self.mute_button.setText(
            "🔇" if muted else "🔊"
    )
    def __init__(self):
        super().__init__()

        self.setWindowTitle("VideoToASCII")
        self.resize(1450, 900)
        self.setMinimumSize(800, 500)

        self.video = None
        self.video_path = None
        self.exporter = None
        self.last_frame = None
        self.audio = AudioPlayer(self)

        self.fps = 30.0
        self.total_frames = 0
        self.speed = 1.0
        self.ascii_width = 120

        self.frame_count = 0
        self.fps_start = time.perf_counter()

        self.anchor_time = 0
        self.anchor_frame = 0

        self.was_playing = False
        self.cinema_mode = False

        self.preferences = QSettings("VideoToASCII", "VideoToASCII")
        self.renderer = ASCIIRenderer(font_size=12)

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.next_frame)

        self.create_interface()

    def create_interface(self):

        container = QWidget()
        self.setCentralWidget(container)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Encabezado compacto

        self.header = QWidget()
        header = QHBoxLayout(self.header)
        header.setContentsMargins(4, 0, 4, 0)

        title = QLabel("VideoToASCII")
        title.setObjectName("title")

        self.file_label = QLabel("Sin video")

        open_button = QPushButton("Abrir video")
        open_button.clicked.connect(self.open_video)

        self.settings_button = QPushButton("Configuración")
        self.settings_button.clicked.connect(
            self.toggle_settings
        )

        cinema_button = QPushButton("Modo cine")
        cinema_button.clicked.connect(self.toggle_cinema)

        header.addWidget(title)
        header.addWidget(self.file_label, 1)
        header.addWidget(open_button)
        export_button = QPushButton("Exportar")
        export_button.clicked.connect(self.export_video)
        header.addWidget(export_button)
        header.addWidget(self.settings_button)
        header.addWidget(cinema_button)

        layout.addWidget(self.header)

        # Área principal expandible

        self.splitter = QSplitter(
            Qt.Orientation.Horizontal
        )

        self.preview_stack = QStackedWidget()

        self.gpu_preview = GPUASCIIRenderer()
        self.gpu_preview.setMinimumSize(1, 1)

        self.cpu_preview = QLabel("Abre un video")
        self.cpu_preview.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.cpu_preview.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Ignored
        )

        self.cpu_preview.setStyleSheet(
            "background: black;"
        )

        self.preview_stack.addWidget(self.gpu_preview)
        self.preview_stack.addWidget(self.cpu_preview)

        self.gpu_preview.installEventFilter(self)
        self.cpu_preview.installEventFilter(self)

        self.splitter.addWidget(self.preview_stack)

        # Panel lateral

        self.settings_panel = QScrollArea()
        self.settings_panel.setWidgetResizable(True)
        self.settings_panel.setMinimumWidth(250)
        self.settings_panel.setMaximumWidth(380)

        settings = QWidget()
        settings_layout = QVBoxLayout(settings)
        settings_layout.setSpacing(14)

        heading = QLabel("Configuración visual")
        heading.setObjectName("heading")

        settings_layout.addWidget(heading)
        settings_layout.addWidget(QLabel("Presets visuales"))
        self.preset_selector = QComboBox()
        settings_layout.addWidget(self.preset_selector)
        preset_buttons = QHBoxLayout()
        for label, handler in (("Guardar", self.save_preset), ("Aplicar", self.apply_preset), ("Eliminar", self.delete_preset)):
            button = QPushButton(label)
            button.clicked.connect(handler)
            preset_buttons.addWidget(button)
        settings_layout.addLayout(preset_buttons)
        self.refresh_presets()

        settings_layout.addWidget(QLabel("Motor gráfico"))

        self.engine_selector = QComboBox()
        self.engine_selector.addItems([
            "GPU - OpenGL",
            "CPU - NumPy"
        ])

        settings_layout.addWidget(self.engine_selector)

        settings_layout.addWidget(QLabel("Estilo ASCII"))

        self.style_selector = QComboBox()
        for style, label in STYLE_LABELS:
            self.style_selector.addItem(label, style)
        saved_style = self.preferences.value("styles/selected", "classic", type=str)
        index = self.style_selector.findData(saved_style)
        self.style_selector.setCurrentIndex(max(0, index))
        settings_layout.addWidget(self.style_selector)

        self.custom_style_panel = QWidget()
        custom_layout = QVBoxLayout(self.custom_style_panel)
        custom_layout.setContentsMargins(0, 0, 0, 0)
        custom_layout.setSpacing(4)
        self.custom_chars = QLineEdit()
        self.custom_chars.setMaxLength(64)
        self.custom_chars.setPlaceholderText(DEFAULT_CUSTOM)
        self.custom_chars.setText(self.preferences.value(
            "styles/custom", DEFAULT_CUSTOM, type=str
        ))
        custom_layout.addWidget(self.custom_chars)
        hint = QLabel("ASCII imprimible, de menor a mayor densidad. El espacio se agrega automáticamente.")
        hint.setWordWrap(True)
        custom_layout.addWidget(hint)
        settings_layout.addWidget(self.custom_style_panel)
        self.custom_style_panel.setVisible(self.style_selector.currentData() == "custom")

        self.word_panel = QWidget()
        word_layout = QVBoxLayout(self.word_panel)
        word_layout.setContentsMargins(0, 0, 0, 0)
        self.word_input = QLineEdit()
        self.word_input.setMaxLength(64)
        self.word_input.setPlaceholderText("gato")
        self.word_input.setText(self.preferences.value("styles/word", "gato", type=str))
        word_layout.addWidget(self.word_input)
        word_hint = QLabel("La palabra se repite en orden en cada fila. Usa caracteres ASCII sin espacios.")
        word_hint.setWordWrap(True)
        word_layout.addWidget(word_hint)
        settings_layout.addWidget(self.word_panel)
        self.word_panel.setVisible(self.style_selector.currentData() == "word")

        settings_layout.addWidget(QLabel("Ajuste del video"))

        self.fit_selector = QComboBox()
        self.fit_selector.addItems([
            "Ajustar",
            "Rellenar",
            "Estirar"
        ])

        settings_layout.addWidget(self.fit_selector)

        self.quality_slider = self.create_slider(
            settings_layout,
            "Resolución ASCII",
            40, 400, 120
        )

        self.zoom_slider = self.create_slider(
            settings_layout,
            "Zoom",
            50, 250, 100
        )

        self.brightness_slider = self.create_slider(
            settings_layout,
            "Brillo",
            25, 200, 100
        )

        self.contrast_slider = self.create_slider(
            settings_layout,
            "Contraste",
            25, 250, 100
        )

        self.saturation_slider = self.create_slider(
            settings_layout,
            "Saturación",
            0, 200, 100
        )

        self.glow_slider = self.create_slider(settings_layout, "Resplandor", 0, 200, 0)

        self.color_checkbox = QCheckBox("Colores RGB")
        style = self.style_selector.currentData()
        self.color_checkbox.setChecked(self.preferences.value(
            self.color_preference_key(style), style != "matrix", type=bool
        ))
        self.update_color_label(style)

        self.white_checkbox = QCheckBox("Ocultar blanco")
        self.black_checkbox = QCheckBox("Ocultar negro")

        self.loop_checkbox = QCheckBox("Repetir video")
        self.loop_checkbox.setChecked(True)

        settings_layout.addWidget(self.color_checkbox)
        settings_layout.addWidget(self.white_checkbox)
        self.white_threshold_slider = self.create_slider(settings_layout, "Umbral blanco", 50, 100, 90)
        settings_layout.addWidget(self.black_checkbox)
        self.black_threshold_slider = self.create_slider(settings_layout, "Umbral negro", 0, 50, 10)
        settings_layout.addWidget(self.loop_checkbox)

        reset_button = QPushButton("Restablecer ajustes")
        reset_button.clicked.connect(self.reset_settings)

        settings_layout.addWidget(reset_button)
        settings_layout.addStretch()

        self.settings_panel.setWidget(settings)

        self.splitter.addWidget(self.settings_panel)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.setSizes([1150, 280])

        layout.addWidget(self.splitter, 1)

        # Barra inferior compacta

        self.bottom = QWidget()
        bottom_layout = QVBoxLayout(self.bottom)
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(4)

        self.progress = QSlider(
            Qt.Orientation.Horizontal
        )

        self.progress.setRange(0, 0)
        self.progress.sliderPressed.connect(self.start_seek)
        self.progress.sliderReleased.connect(self.finish_seek)

        bottom_layout.addWidget(self.progress)

        controls = QHBoxLayout()

        self.play_button = QPushButton("▶")
        self.play_button.setToolTip("Reproducir o pausar")
        self.play_button.clicked.connect(self.toggle_play)

        stop_button = QPushButton("■")
        stop_button.setToolTip("Detener")
        stop_button.clicked.connect(self.stop_video)

        controls.addWidget(self.play_button)
        controls.addWidget(stop_button)

        self.time_label = QLabel("00:00 / 00:00")
        controls.addWidget(self.time_label)

        self.speed_selector = QComboBox()
        self.speed_selector.addItems([
            "0.25x",
            "0.5x",
            "0.75x",
            "1.0x",
            "1.25x",
            "1.5x",
            "2.0x"
        ])

        self.speed_selector.setCurrentText("1.0x")
        self.speed_selector.currentTextChanged.connect(
            self.change_speed
        )

        controls.addWidget(self.speed_selector)

        self.mute_button = QPushButton("🔊")
        self.mute_button.setCheckable(True)
        self.mute_button.setToolTip("Silenciar audio")

        self.mute_button.toggled.connect(
            self.toggle_mute
        )

        controls.addWidget(self.mute_button)

        self.volume_slider = QSlider(
            Qt.Orientation.Horizontal
        )

        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(70)
        self.volume_slider.setFixedWidth(100)

        self.volume_slider.valueChanged.connect(
            self.audio.set_volume
        )

        controls.addWidget(self.volume_slider)
        controls.addStretch()

        self.status = QLabel("GPU | Listo")
        controls.addWidget(self.status)

        fullscreen_button = QPushButton("⛶")
        fullscreen_button.setToolTip("Pantalla completa")
        fullscreen_button.clicked.connect(
            self.toggle_fullscreen
        )

        controls.addWidget(fullscreen_button)

        bottom_layout.addLayout(controls)
        layout.addWidget(self.bottom)

        # Conectar configuraciones

        for slider in [
            self.quality_slider,
            self.zoom_slider,
            self.brightness_slider,
            self.contrast_slider,
            self.saturation_slider, self.glow_slider, self.white_threshold_slider, self.black_threshold_slider
        ]:
            slider.valueChanged.connect(
                self.update_settings
            )

        self.fit_selector.currentIndexChanged.connect(
            self.update_settings
        )

        self.engine_selector.currentIndexChanged.connect(
            self.change_engine
        )

        self.style_selector.currentIndexChanged.connect(self.change_style)
        self.custom_chars.textChanged.connect(self.update_settings)
        self.word_input.textChanged.connect(self.update_settings)

        self.color_checkbox.toggled.connect(
            self.update_settings
        )

        self.white_checkbox.toggled.connect(self.update_settings)
        self.black_checkbox.toggled.connect(self.update_settings)

        self.shortcuts = []

        for key, action in [
            ("Space", self.toggle_play),
            ("F11", self.toggle_fullscreen),
            ("Escape", self.exit_fullscreen),
            ("C", self.toggle_cinema),
            ("H", self.toggle_settings)
        ]:

            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(action)
            self.shortcuts.append(shortcut)

        self.apply_styles()
        self.restore_last_settings()
        self.update_settings()

    def create_slider(
        self, layout, name,
        minimum, maximum, value
    ):

        row = QHBoxLayout()

        label = QLabel(name)
        value_label = QLabel(str(value))

        row.addWidget(label)
        row.addStretch()
        row.addWidget(value_label)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setValue(value)

        slider.valueChanged.connect(
            lambda v: value_label.setText(str(v))
        )

        layout.addLayout(row)
        layout.addWidget(slider)

        return slider

    def apply_styles(self):

        self.setStyleSheet("""
            QWidget {
                background-color: #101216;
                color: #e5e7eb;
                font-size: 13px;
            }

            QLabel#title {
                font-size: 22px;
                font-weight: bold;
            }

            QLabel#heading {
                font-size: 16px;
                font-weight: bold;
            }

            QPushButton, QComboBox {
                background: #222731;
                border: 1px solid #343b48;
                border-radius: 5px;
                padding: 6px 10px;
            }

            QPushButton:hover {
                background: #343c49;
            }

            QScrollArea {
                border: none;
            }

            QSplitter::handle {
                background: #252b35;
                width: 4px;
            }

            QSlider::groove:horizontal {
                background: #343b48;
                height: 4px;
                border-radius: 2px;
            }

            QSlider::handle:horizontal {
                background: #60a5fa;
                width: 12px;
                margin: -4px 0;
                border-radius: 6px;
            }
        """)

    def export_video(self):
        if not self.video_path or self.exporter is not None:
            return
        if self.engine_selector.currentIndex() != 0:
            QMessageBox.information(self, "Exportar", "Selecciona GPU - OpenGL para exportar con los mismos ajustes visuales.")
            return
        options_dialog = ExportDialog(self)
        if not options_dialog.exec():
            return
        options = options_dialog.options()
        extension = options["output_format"]
        destination, _ = QFileDialog.getSaveFileName(
            self, "Exportar " + extension.upper(), str(Path(self.video_path).with_name(Path(self.video_path).stem + "_ASCII." + extension)), extension.upper() + " (*." + extension + ")"
        )
        if not destination:
            return
        if not destination.lower().endswith("." + extension):
            destination += "." + extension
        if Path(destination).resolve() == Path(self.video_path).resolve():
            QMessageBox.warning(self, "Exportar", "Elige un archivo diferente al original.")
            return
        self.pause_video()
        settings = {key: getattr(self.gpu_preview, key) for key in (
            "ascii_width", "zoom", "fit_mode", "colored", "remove_white", "brightness", "contrast", "saturation",
            "style", "custom_chars", "remove_black", "white_threshold", "black_threshold", "glow"
        )}
        dialog = QProgressDialog(f"Exportando ASCII en {options['width']} × {options['height']} a {options['output_fps']} FPS...", "Cancelar", 0, 100, self)
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.setMinimumDuration(0)
        exporter = VideoExporter(self.video_path, destination, settings, self, **options)
        self.exporter = exporter
        def finish(message, error=False):
            dialog.close()
            dialog.deleteLater()
            self.exporter = None
            exporter.deleteLater()
            if message:
                if error:
                    QMessageBox.warning(self, "Exportación", message)
                else:
                    QMessageBox.information(self, "Exportación", message)
        exporter.progress.connect(dialog.setValue)
        exporter.finished.connect(lambda path: finish("Video guardado en:\n" + path))
        exporter.failed.connect(lambda error: finish(error, True))
        exporter.cancelled.connect(lambda: finish(""))
        dialog.canceled.connect(exporter.cancel)
        dialog.show()
        QTimer.singleShot(0, exporter.start)

    def open_video(self):

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar video",
            str(Path(__file__).parent / "videos"),
            "Videos (*.mp4 *.avi *.mov *.mkv *.webm)"
        )

        if not path:
            return

        new_video = cv2.VideoCapture(path)

        if not new_video.isOpened():
            new_video.release()
            self.status.setText("Error al abrir video")
            return

        self.timer.stop()

        if self.video is not None:
            self.video.release()

        self.video = new_video
        self.video_path = path
        self.audio.load(path)
        self.audio.set_speed(self.speed)

        fps = self.video.get(cv2.CAP_PROP_FPS)

        self.fps = (
            fps if math.isfinite(fps) and fps > 0
            else 30.0
        )

        self.total_frames = max(
            0,
            int(self.video.get(cv2.CAP_PROP_FRAME_COUNT))
        )

        self.progress.setRange(
            0, max(0, self.total_frames - 1)
        )

        self.progress.setValue(0)
        self.last_frame = None

        self.file_label.setText(Path(path).name)

        self.play_video()

    
    def play_video(self):

        if self.video is None:
            return

        position = int(
            self.video.get(cv2.CAP_PROP_POS_FRAMES)
        )

        if self.total_frames > 0 and position >= self.total_frames:
            self.video.set(cv2.CAP_PROP_POS_FRAMES, 0)
            position = 0

        self.frame_count = 0
        self.fps_start = time.perf_counter()

        self.anchor_time = time.perf_counter()
        self.anchor_frame = position

        self.audio.set_speed(self.speed)
        self.audio.seek(position / self.fps)
        self.audio.play()

        self.timer.start(
            max(1, round(1000 / (self.fps * self.speed)))
        )

        self.play_button.setText("Ⅱ")


    def pause_video(self):
        self.audio.pause()
        self.timer.stop()
        self.play_button.setText("▶")
        self.status.setText("Pausado")

    def toggle_play(self):

        if self.timer.isActive():
            self.pause_video()
        else:
            self.play_video()

    def stop_video(self):
        self.audio.stop()
        self.pause_video()

        if self.video is not None:

            self.video.set(cv2.CAP_PROP_POS_FRAMES, 0)

            success, frame = self.video.read()

            if success:
                self.last_frame = frame
                self.render_frame(frame)

            self.video.set(cv2.CAP_PROP_POS_FRAMES, 0)

        self.progress.setValue(0)
        self.update_time(0)
        self.status.setText("Detenido")

    def change_speed(self, text):
        self.audio.set_speed(self.speed)
        self.speed = float(text.replace("x", ""))

        if self.timer.isActive():
            self.play_video()

    def change_engine(self, index):

        self.preview_stack.setCurrentIndex(index)
        self.update_settings()

    def read_presets(self):
        try:
            data = json.loads(self.preferences.value('presets/data', '{}', type=str))
            return data if isinstance(data, dict) else {}
        except (ValueError, TypeError):
            return {}

    def refresh_presets(self, selected=None):
        current = selected or self.preset_selector.currentText()
        self.preset_selector.clear()
        self.preset_selector.addItems(sorted(self.read_presets(), key=str.casefold))
        index = self.preset_selector.findText(current)
        if index >= 0:
            self.preset_selector.setCurrentIndex(index)

    def preset_widgets(self):
        return {'resolution': self.quality_slider, 'zoom': self.zoom_slider,
                'brightness': self.brightness_slider, 'contrast': self.contrast_slider,
                'saturation': self.saturation_slider, 'white_threshold': self.white_threshold_slider,
                'black_threshold': self.black_threshold_slider, 'glow': self.glow_slider}

    def save_preset(self):
        name, ok = QInputDialog.getText(self, 'Guardar preset', 'Nombre del preset:')
        name = name.strip()
        if not ok or not name:
            return
        presets = self.read_presets()
        if name in presets and QMessageBox.question(self, 'Reemplazar preset', f'¿Reemplazar «{name}»?') != QMessageBox.StandardButton.Yes:
            return
        data = self.collect_visual_settings()
        presets[name] = data
        self.preferences.setValue('presets/data', json.dumps(presets, ensure_ascii=False))
        self.preferences.sync()
        self.refresh_presets(name)

    def collect_visual_settings(self):
        data = {key: widget.value() for key, widget in self.preset_widgets().items()}
        data.update(style=self.style_selector.currentData(), custom=self.custom_chars.text(), word=self.word_input.text(),
                    fit=self.fit_selector.currentIndex(), color=self.color_checkbox.isChecked(),
                    white=self.white_checkbox.isChecked(), black=self.black_checkbox.isChecked())
        return data

    def apply_preset(self):
        data = self.read_presets().get(self.preset_selector.currentText())
        self.apply_visual_settings(data)

    def apply_visual_settings(self, data):
        if not isinstance(data, dict):
            return
        self.style_selector.setCurrentIndex(max(0, self.style_selector.findData(data.get('style', 'classic'))))
        self.custom_chars.setText(str(data.get('custom', DEFAULT_CUSTOM)))
        self.word_input.setText(str(data.get('word', 'gato')))
        for key, widget in self.preset_widgets().items():
            if key in data:
                widget.setValue(int(data[key]))
        self.fit_selector.setCurrentIndex(int(data.get('fit', 0)))
        self.color_checkbox.setChecked(bool(data.get('color', True)))
        self.white_checkbox.setChecked(bool(data.get('white', False)))
        self.black_checkbox.setChecked(bool(data.get('black', False)))
        self.update_settings()

    def restore_last_settings(self):
        try:
            data = json.loads(self.preferences.value('last/visual', '{}', type=str))
            if data:
                self.apply_visual_settings(data)
        except (TypeError, ValueError, KeyError):
            pass

    def delete_preset(self):
        name = self.preset_selector.currentText()
        presets = self.read_presets()
        if name not in presets:
            return
        if QMessageBox.question(self, 'Eliminar preset', f'¿Eliminar «{name}»?') != QMessageBox.StandardButton.Yes:
            return
        del presets[name]
        self.preferences.setValue('presets/data', json.dumps(presets, ensure_ascii=False))
        self.preferences.sync()
        self.refresh_presets()

    @staticmethod
    def color_preference_key(style):
        return "styles/matrix_rgb" if style == "matrix" else "styles/normal_rgb"

    def update_color_label(self, style):
        self.color_checkbox.setText(
            "Colores RGB (si no, verde Matrix)" if style == "matrix" else "Colores RGB"
        )

    def change_style(self, *_):
        style = self.style_selector.currentData()
        self.custom_style_panel.setVisible(style == "custom")
        self.word_panel.setVisible(style == "word")
        self.update_color_label(style)
        blocked = self.color_checkbox.blockSignals(True)
        try:
            self.color_checkbox.setChecked(self.preferences.value(
                self.color_preference_key(style), style != "matrix", type=bool
            ))
        finally:
            self.color_checkbox.blockSignals(blocked)
        self.update_settings()

    def update_settings(self, *_):

        self.ascii_width = self.quality_slider.value()

        gpu = self.gpu_preview
        style = self.style_selector.currentData()
        custom = self.word_input.text() if style == "word" else self.custom_chars.text()
        self.preferences.setValue("styles/selected", style)
        self.preferences.setValue("styles/custom", self.custom_chars.text())
        self.preferences.setValue("styles/word", self.word_input.text())
        self.preferences.setValue(self.color_preference_key(style), self.color_checkbox.isChecked())
        gpu.style = self.renderer.style = style
        gpu.custom_chars = self.renderer.custom_chars = custom

        gpu.ascii_width = self.ascii_width
        gpu.zoom = self.zoom_slider.value() / 100

        gpu.fit_mode = [
            "fit", "fill", "stretch"
        ][self.fit_selector.currentIndex()]

        gpu.colored = self.color_checkbox.isChecked()
        gpu.glow = self.glow_slider.value() / 100
        gpu.remove_white = self.white_checkbox.isChecked()
        gpu.remove_black = self.black_checkbox.isChecked()
        gpu.white_threshold = self.white_threshold_slider.value() / 100
        gpu.black_threshold = self.black_threshold_slider.value() / 100

        gpu.brightness = self.brightness_slider.value() / 100
        gpu.contrast = self.contrast_slider.value() / 100
        gpu.saturation = self.saturation_slider.value() / 100

        gpu_active = self.engine_selector.currentIndex() == 0

        for control in [
            self.fit_selector,
            self.zoom_slider,
            self.brightness_slider,
            self.contrast_slider,
            self.saturation_slider,
            self.white_checkbox, self.black_checkbox, self.white_threshold_slider, self.black_threshold_slider, self.glow_slider
        ]:
            control.setEnabled(gpu_active)

        if self.last_frame is not None:
            self.render_frame(self.last_frame)

    def reset_settings(self):

        self.quality_slider.setValue(120)
        self.zoom_slider.setValue(100)
        self.brightness_slider.setValue(100)
        self.contrast_slider.setValue(100)
        self.saturation_slider.setValue(100)

        self.fit_selector.setCurrentIndex(0)
        self.style_selector.setCurrentIndex(0)
        self.color_checkbox.setChecked(True)
        self.white_checkbox.setChecked(False)
        self.black_checkbox.setChecked(False)
        self.white_threshold_slider.setValue(90)
        self.black_threshold_slider.setValue(10)
        self.glow_slider.setValue(0)

    def next_frame(self):

        if self.video is None:
            return

        elapsed = time.perf_counter() - self.anchor_time

        target = self.anchor_frame + int(
            elapsed * self.fps * self.speed
        )

        current = int(
            self.video.get(cv2.CAP_PROP_POS_FRAMES)
        )

        if target > current + 1:

            for _ in range(min(target - current, 10)):

                if not self.video.grab():
                    break

        success, frame = self.video.read()

        if not success:

            if self.loop_checkbox.isChecked():

                self.video.set(cv2.CAP_PROP_POS_FRAMES, 0)

                self.anchor_time = time.perf_counter()
                self.anchor_frame = 0
                self.audio.seek(0)
                self.audio.play()
                success, frame = self.video.read()

            if not success:
                self.pause_video()
                self.status.setText("Video finalizado")
                return

        self.last_frame = frame
        self.render_frame(frame)

        position = max(
            0,
            int(self.video.get(cv2.CAP_PROP_POS_FRAMES)) - 1
        )

        if not self.progress.isSliderDown():
            self.progress.setValue(position)

        self.update_time(position)

        self.frame_count += 1

        now = time.perf_counter()
        elapsed = now - self.fps_start

        if elapsed >= 1:

            real_fps = self.frame_count / elapsed

            engine = (
                "GPU"
                if self.engine_selector.currentIndex() == 0
                else "CPU"
            )

            self.status.setText(
                f"{engine} | "
                f"{real_fps:.1f} FPS | "
                f"{self.ascii_width} chars"
            )

            self.frame_count = 0
            self.fps_start = now

    def render_frame(self, frame):

        if self.engine_selector.currentIndex() == 0:

            self.gpu_preview.set_frame(frame)

        else:

            image = self.renderer.render(
                frame,
                width=self.ascii_width,
                colored=self.color_checkbox.isChecked()
            )

            pixmap = QPixmap.fromImage(image)

            pixmap = pixmap.scaled(
                self.cpu_preview.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )

            self.cpu_preview.setPixmap(pixmap)

    def start_seek(self):

        if self.video is None:
            return

        self.was_playing = self.timer.isActive()

        self.timer.stop()
        self.audio.pause()

    def finish_seek(self):

        if self.video is None:
            return

        position = self.progress.value()

        self.timer.stop()
        self.audio.pause()

        # Cambiar la posición del video
        self.video.set(
            cv2.CAP_PROP_POS_FRAMES,
            position
        )

        success, frame = self.video.read()

        if not success:
            self.status.setText("Error al cambiar posición")

            if self.was_playing:
                self.play_video()

            return

        # Mostrar inmediatamente el fotograma
        self.last_frame = frame
        self.render_frame(frame)

        # Sincronizar el audio
        self.audio.seek(position / self.fps)

        # Reiniciar las referencias temporales
        self.anchor_time = time.perf_counter()

        self.anchor_frame = int(
            self.video.get(cv2.CAP_PROP_POS_FRAMES)
        )

        self.progress.setValue(position)
        self.update_time(position)

        # Continuar si estaba reproduciendo
        if self.was_playing:

            self.audio.play()

            self.timer.start(
                max(
                    1,
                    round(1000 / (self.fps * self.speed))
                )
            )

            self.play_button.setText("Ⅱ")

        else:

            self.play_button.setText("▶")
            self.status.setText("Pausado")

    def update_time(self, position):

        def format_time(seconds):

            minutes = int(seconds // 60)
            seconds = int(seconds % 60)

            return f"{minutes:02d}:{seconds:02d}"

        self.time_label.setText(
            f"{format_time(position / self.fps)} / "
            f"{format_time(self.total_frames / self.fps)}"
        )

    def toggle_settings(self):

        if not self.cinema_mode:

            self.settings_panel.setVisible(
                not self.settings_panel.isVisible()
            )

    def toggle_cinema(self):

        self.cinema_mode = not self.cinema_mode

        self.header.setVisible(not self.cinema_mode)
        self.bottom.setVisible(not self.cinema_mode)
        self.settings_panel.setVisible(not self.cinema_mode)

        if self.cinema_mode:
            self.centralWidget().layout().setContentsMargins(
                0, 0, 0, 0
            )
        else:
            self.centralWidget().layout().setContentsMargins(
                8, 8, 8, 8
            )

    def toggle_fullscreen(self):

        if self.isFullScreen():

            self.exit_fullscreen()

        else:

            if not self.cinema_mode:
                self.toggle_cinema()

            self.showFullScreen()

    def exit_fullscreen(self):

        if self.isFullScreen():
            self.showNormal()

        if self.cinema_mode:
            self.toggle_cinema()

    def eventFilter(self, obj, event):

        if obj in [self.gpu_preview, self.cpu_preview]:

            if event.type() == QEvent.Type.MouseButtonDblClick:

                self.toggle_fullscreen()
                return True

            if event.type() == QEvent.Type.Wheel:

                if self.engine_selector.currentIndex() == 0:

                    delta = event.angleDelta().y()

                    self.zoom_slider.setValue(
                        self.zoom_slider.value()
                        + (5 if delta > 0 else -5)
                    )

                    return True

        return super().eventFilter(obj, event)

    def resizeEvent(self, event):

        super().resizeEvent(event)

        if (
            self.last_frame is not None
            and self.engine_selector.currentIndex() == 1
        ):
            self.render_frame(self.last_frame)

    def closeEvent(self, event):
        if self.exporter is not None:
            self.exporter.cancel()
        self.preferences.setValue('last/visual', json.dumps(self.collect_visual_settings(), ensure_ascii=False))
        self.preferences.sync()
        self.audio.stop()
        self.timer.stop()

        if self.video is not None:
            self.video.release()

        event.accept()


if __name__ == "__main__":

    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)

    fmt.setProfile(
        QSurfaceFormat.OpenGLContextProfile.CoreProfile
    )

    QSurfaceFormat.setDefaultFormat(fmt)

    app = QApplication(sys.argv)

    window = VideoToASCII()
    window.showMaximized()

    sys.exit(app.exec())
