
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
    QFrame
)

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import (
    QPixmap,
    QSurfaceFormat,
    QShortcut,
    QKeySequence
)

from renderer import ASCIIRenderer
from gpu_renderer import GPUASCIIRenderer


class VideoToASCII(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("VideoToASCII")
        self.resize(1250, 850)

        self.video = None
        self.last_frame = None

        self.fps = 30.0
        self.total_frames = 0
        self.speed = 1.0
        self.ascii_width = 150

        self.frame_count = 0
        self.fps_start = time.perf_counter()

        self.anchor_time = 0
        self.anchor_frame = 0

        self.renderer = ASCIIRenderer(font_size=12)

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.next_frame)

        self.create_interface()

    def create_interface(self):

        container = QWidget()
        self.setCentralWidget(container)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # Encabezado

        header = QHBoxLayout()

        title = QLabel("VideoToASCII")
        title.setObjectName("title")

        header.addWidget(title)
        header.addStretch()

        self.engine_selector = QComboBox()
        self.engine_selector.addItems([
            "GPU - OpenGL",
            "CPU - NumPy"
        ])

        header.addWidget(QLabel("Motor:"))
        header.addWidget(self.engine_selector)

        layout.addLayout(header)

        # Selector de video

        file_layout = QHBoxLayout()

        self.file_label = QLabel("Ningún video seleccionado")

        open_button = QPushButton("Seleccionar video")
        open_button.clicked.connect(self.open_video)

        file_layout.addWidget(self.file_label, 1)
        file_layout.addWidget(open_button)

        layout.addLayout(file_layout)

        # Motores de visualización

        self.preview_stack = QStackedWidget()

        self.gpu_preview = GPUASCIIRenderer()

        self.cpu_preview = QLabel("Selecciona un video")
        self.cpu_preview.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.cpu_preview.setMinimumSize(400, 350)
        self.cpu_preview.setStyleSheet(
            "background-color: black;"
        )

        self.preview_stack.addWidget(self.gpu_preview)
        self.preview_stack.addWidget(self.cpu_preview)

        layout.addWidget(self.preview_stack, 1)

        # Barra de progreso

        progress_layout = QHBoxLayout()

        self.time_label = QLabel("00:00 / 00:00")

        self.progress = QSlider(
            Qt.Orientation.Horizontal
        )

        self.progress.setRange(0, 0)

        self.progress.sliderPressed.connect(
            self.start_seek
        )

        self.progress.sliderReleased.connect(
            self.finish_seek
        )

        progress_layout.addWidget(self.progress, 1)
        progress_layout.addWidget(self.time_label)

        layout.addLayout(progress_layout)

        # Controles de reproducción

        controls = QHBoxLayout()

        buttons = [
            ("Reproducir", self.play_video),
            ("Pausar", self.pause_video),
            ("Detener", self.stop_video),
            ("Pantalla completa", self.toggle_fullscreen)
        ]

        for text, action in buttons:

            button = QPushButton(text)
            button.clicked.connect(action)

            controls.addWidget(button)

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

        layout.addLayout(controls)

        # Configuración visual

        settings = QFrame()
        settings.setObjectName("settings")

        settings_layout = QVBoxLayout(settings)

        self.quality_slider = self.create_slider(
            settings_layout,
            "Resolución",
            40, 400, 150,
            self.change_quality
        )

        self.brightness_slider = self.create_slider(
            settings_layout,
            "Brillo",
            25, 200, 100,
            self.update_settings
        )

        self.contrast_slider = self.create_slider(
            settings_layout,
            "Contraste",
            25, 250, 100,
            self.update_settings
        )

        self.saturation_slider = self.create_slider(
            settings_layout,
            "Saturación",
            0, 200, 100,
            self.update_settings
        )

        options = QHBoxLayout()

        self.color_checkbox = QCheckBox("Colores RGB")
        self.color_checkbox.setChecked(True)

        self.loop_checkbox = QCheckBox("Bucle")
        self.loop_checkbox.setChecked(True)

        self.white_checkbox = QCheckBox("Ocultar blanco")

        self.color_checkbox.toggled.connect(
            self.update_settings
        )

        self.white_checkbox.toggled.connect(
            self.update_settings
        )

        reset_button = QPushButton("Restablecer")
        reset_button.clicked.connect(self.reset_settings)

        options.addWidget(self.color_checkbox)
        options.addWidget(self.loop_checkbox)
        options.addWidget(self.white_checkbox)
        options.addStretch()
        options.addWidget(reset_button)

        settings_layout.addLayout(options)

        layout.addWidget(settings)

        # Estado

        self.status = QLabel("Listo - Motor GPU")
        layout.addWidget(self.status)

        self.engine_selector.currentIndexChanged.connect(
            self.change_engine
        )

        self.escape_shortcut = QShortcut(
            QKeySequence("Escape"), self
        )

        self.escape_shortcut.activated.connect(
            self.exit_fullscreen
        )

        self.apply_styles()
        self.update_settings()

    def create_slider(
        self, layout, name,
        minimum, maximum, value, callback
    ):

        row = QHBoxLayout()

        label = QLabel(name)
        label.setMinimumWidth(100)

        slider = QSlider(Qt.Orientation.Horizontal)

        slider.setRange(minimum, maximum)
        slider.setValue(value)

        value_label = QLabel(str(value))
        value_label.setMinimumWidth(40)

        slider.valueChanged.connect(
            lambda v: value_label.setText(str(v))
        )

        slider.valueChanged.connect(callback)

        row.addWidget(label)
        row.addWidget(slider, 1)
        row.addWidget(value_label)

        layout.addLayout(row)

        return slider

    def apply_styles(self):

        self.setStyleSheet("""
            QWidget {
                background-color: #111318;
                color: #e5e7eb;
                font-size: 14px;
            }

            QLabel#title {
                font-size: 28px;
                font-weight: bold;
            }

            QFrame#settings {
                background-color: #191d25;
                border: 1px solid #303642;
                border-radius: 8px;
            }

            QPushButton, QComboBox {
                background-color: #252b36;
                border: 1px solid #3b4352;
                border-radius: 6px;
                padding: 8px 14px;
            }

            QPushButton:hover {
                background-color: #364152;
            }

            QSlider::groove:horizontal {
                background: #343b48;
                height: 5px;
                border-radius: 2px;
            }

            QSlider::handle:horizontal {
                background: #60a5fa;
                width: 14px;
                margin: -5px 0;
                border-radius: 7px;
            }
        """)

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
            self.status.setText("Error al abrir el video")
            return

        self.timer.stop()

        if self.video is not None:
            self.video.release()

        self.video = new_video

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

        self.frame_count = 0
        self.fps_start = time.perf_counter()

        self.anchor_time = time.perf_counter()

        self.anchor_frame = int(
            self.video.get(cv2.CAP_PROP_POS_FRAMES)
        )

        interval = max(
            1, round(1000 / (self.fps * self.speed))
        )

        self.timer.start(interval)

        self.status.setText("Reproduciendo")

    def pause_video(self):

        self.timer.stop()
        self.status.setText("Pausado")

    def stop_video(self):

        self.timer.stop()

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

        self.speed = float(text.replace("x", ""))

        if self.timer.isActive():
            self.play_video()

    def change_quality(self, value):

        self.ascii_width = value
        self.update_settings()

    def change_engine(self, index):

        self.preview_stack.setCurrentIndex(index)

        self.update_settings()

        engine = "GPU" if index == 0 else "CPU"

        self.status.setText(f"Motor activo: {engine}")

    def update_settings(self, *_):

        self.gpu_preview.ascii_width = self.ascii_width

        self.gpu_preview.colored = (
            self.color_checkbox.isChecked()
        )

        self.gpu_preview.remove_white = (
            self.white_checkbox.isChecked()
        )

        self.gpu_preview.brightness = (
            self.brightness_slider.value() / 100
        )

        self.gpu_preview.contrast = (
            self.contrast_slider.value() / 100
        )

        self.gpu_preview.saturation = (
            self.saturation_slider.value() / 100
        )

        gpu_active = self.engine_selector.currentIndex() == 0

        self.brightness_slider.setEnabled(gpu_active)
        self.contrast_slider.setEnabled(gpu_active)
        self.saturation_slider.setEnabled(gpu_active)
        self.white_checkbox.setEnabled(gpu_active)

        if self.last_frame is not None:
            self.render_frame(self.last_frame)

    def reset_settings(self):

        self.quality_slider.setValue(150)
        self.brightness_slider.setValue(100)
        self.contrast_slider.setValue(100)
        self.saturation_slider.setValue(100)

        self.color_checkbox.setChecked(True)
        self.white_checkbox.setChecked(False)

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

        # Saltar fotogramas si la reproducción se atrasa.

        if target > current + 1:

            frames_to_skip = min(target - current, 10)

            for _ in range(frames_to_skip):

                if not self.video.grab():
                    break

        success, frame = self.video.read()

        if not success:

            if self.loop_checkbox.isChecked():

                self.video.set(
                    cv2.CAP_PROP_POS_FRAMES, 0
                )

                self.anchor_time = time.perf_counter()
                self.anchor_frame = 0

                success, frame = self.video.read()

            if not success:

                self.timer.stop()
                self.status.setText("Video finalizado")
                return

        self.last_frame = frame

        self.render_frame(frame)

        position = max(
            0,
            int(
                self.video.get(cv2.CAP_PROP_POS_FRAMES)
            ) - 1
        )

        if not self.progress.isSliderDown():
            self.progress.setValue(position)

        self.update_time(position)

        self.frame_count += 1

        now = time.perf_counter()
        elapsed = now - self.fps_start

        if elapsed >= 1.0:

            real_fps = self.frame_count / elapsed

            engine = (
                "GPU"
                if self.engine_selector.currentIndex() == 0
                else "CPU"
            )

            self.status.setText(
                f"Motor: {engine} | "
                f"FPS procesados: {real_fps:.1f} | "
                f"Objetivo: {self.fps * self.speed:.1f} | "
                f"Resolución: {self.ascii_width}"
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

        self.was_playing = self.timer.isActive()
        self.timer.stop()

    def finish_seek(self):

        if self.video is None:
            return

        position = self.progress.value()

        self.video.set(
            cv2.CAP_PROP_POS_FRAMES, position
        )

        success, frame = self.video.read()

        if success:

            self.last_frame = frame
            self.render_frame(frame)

        self.update_time(position)

        if getattr(self, "was_playing", False):
            self.play_video()

    def update_time(self, position):

        current = position / self.fps
        duration = self.total_frames / self.fps

        def format_time(seconds):

            minutes = int(seconds // 60)
            seconds = int(seconds % 60)

            return f"{minutes:02d}:{seconds:02d}"

        self.time_label.setText(
            f"{format_time(current)} / "
            f"{format_time(duration)}"
        )

    def toggle_fullscreen(self):

        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def exit_fullscreen(self):

        if self.isFullScreen():
            self.showNormal()

    def resizeEvent(self, event):

        super().resizeEvent(event)

        if self.last_frame is not None:
            self.render_frame(self.last_frame)

    def closeEvent(self, event):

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
    window.show()

    sys.exit(app.exec())
