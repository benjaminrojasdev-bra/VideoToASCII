
import sys
import cv2
import numpy as np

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
    QCheckBox
)

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap, QPainter, QFont, QColor, QFontMetrics

from converter import ASCII_CHARS


class VideoToASCII(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("VideoToASCII")
        self.resize(1100, 800)

        self.video = None
        self.fps = 30
        self.ascii_width = 100
        self.last_frame = None

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.next_frame)

        self.create_interface()

    def create_interface(self):

        container = QWidget()
        self.setCentralWidget(container)

        layout = QVBoxLayout(container)

        title = QLabel("VideoToASCII")
        title.setStyleSheet(
            "font-size: 28px; font-weight: bold;"
        )

        layout.addWidget(title)

        self.file_label = QLabel("Ningún video seleccionado")

        select_button = QPushButton("Seleccionar video")
        select_button.clicked.connect(self.open_video)

        file_layout = QHBoxLayout()
        file_layout.addWidget(self.file_label, 1)
        file_layout.addWidget(select_button)

        layout.addLayout(file_layout)

        self.preview = QLabel("Selecciona un video para comenzar")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(400, 350)
        self.preview.setStyleSheet(
            "background-color: black; border-radius: 8px;"
        )

        layout.addWidget(self.preview, 1)

        controls = QHBoxLayout()

        play_button = QPushButton("Reproducir")
        play_button.clicked.connect(self.play_video)

        pause_button = QPushButton("Pausar")
        pause_button.clicked.connect(self.pause_video)

        stop_button = QPushButton("Detener")
        stop_button.clicked.connect(self.stop_video)

        controls.addWidget(play_button)
        controls.addWidget(pause_button)
        controls.addWidget(stop_button)

        layout.addLayout(controls)

        self.quality_label = QLabel("Resolución: 100 caracteres")
        layout.addWidget(self.quality_label)

        self.quality_slider = QSlider(Qt.Orientation.Horizontal)
        self.quality_slider.setRange(40, 200)
        self.quality_slider.setValue(100)
        self.quality_slider.valueChanged.connect(self.change_quality)

        layout.addWidget(self.quality_slider)

        options = QHBoxLayout()

        self.color_checkbox = QCheckBox("Colores RGB")
        self.color_checkbox.setChecked(True)
        self.color_checkbox.toggled.connect(self.refresh_preview)

        self.loop_checkbox = QCheckBox("Reproducción en bucle")
        self.loop_checkbox.setChecked(True)

        options.addWidget(self.color_checkbox)
        options.addWidget(self.loop_checkbox)
        options.addStretch()

        layout.addLayout(options)

        self.status = QLabel("Listo")
        layout.addWidget(self.status)

        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #15171c;
                color: #eeeeee;
                font-size: 14px;
            }

            QPushButton {
                background-color: #303641;
                border: 1px solid #454c59;
                border-radius: 6px;
                padding: 10px 18px;
            }

            QPushButton:hover {
                background-color: #454e60;
            }

            QSlider::groove:horizontal {
                height: 6px;
                background: #343944;
                border-radius: 3px;
            }

            QSlider::handle:horizontal {
                background: #60a5fa;
                width: 16px;
                margin: -5px 0;
                border-radius: 8px;
            }
        """)

    def open_video(self):

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar video",
            "",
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
        self.fps = fps if fps > 0 else 30

        self.file_label.setText(path)
        self.status.setText("Video cargado correctamente")

        self.play_video()

    def play_video(self):

        if self.video is not None:
            self.timer.start(max(1, round(1000 / self.fps)))
            self.status.setText("Reproduciendo")

    def pause_video(self):

        self.timer.stop()
        self.status.setText("Pausado")

    def stop_video(self):

        self.timer.stop()

        if self.video is not None:
            self.video.set(cv2.CAP_PROP_POS_FRAMES, 0)

        self.last_frame = None
        self.preview.clear()
        self.preview.setText("Reproducción detenida")
        self.status.setText("Detenido")

    def change_quality(self, value):

        self.ascii_width = value

        self.quality_label.setText(
            f"Resolución: {value} caracteres"
        )

        self.refresh_preview()

    def refresh_preview(self, *_):

        if self.last_frame is not None:
            self.render_ascii(self.last_frame)

    def next_frame(self):

        if self.video is None:
            return

        success, frame = self.video.read()

        if not success:

            if self.loop_checkbox.isChecked():
                self.video.set(cv2.CAP_PROP_POS_FRAMES, 0)
                success, frame = self.video.read()

            if not success:
                self.timer.stop()
                self.status.setText("Video finalizado")
                return

        self.last_frame = frame
        self.render_ascii(frame)

    def render_ascii(self, frame):

        original_height, original_width = frame.shape[:2]

        font = QFont("Consolas")
        font.setPixelSize(12)

        metrics = QFontMetrics(font)

        char_width = max(1, metrics.horizontalAdvance("M"))
        char_height = metrics.height()

        width = self.ascii_width

        height = max(
            1,
            int(
                width
                * original_height / original_width
                * char_width / char_height
            )
        )

        resized = cv2.resize(
            frame,
            (width, height),
            interpolation=cv2.INTER_AREA
        )

        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

        indices = (
            gray.astype(np.float32) / 255
            * (len(ASCII_CHARS) - 1)
        ).astype(int)

        image = QImage(
            width * char_width,
            height * char_height,
            QImage.Format.Format_RGB32
        )

        image.fill(QColor("black"))

        painter = QPainter(image)
        painter.setFont(font)

        colored = self.color_checkbox.isChecked()

        for y in range(height):
            for x in range(width):

                char = ASCII_CHARS[indices[y, x]]

                if char == " ":
                    continue

                if colored:
                    r, g, b = rgb[y, x]
                    painter.setPen(
                        QColor(int(r), int(g), int(b))
                    )
                else:
                    painter.setPen(QColor("white"))

                painter.drawText(
                    x * char_width,
                    y * char_height + metrics.ascent(),
                    char
                )

        painter.end()

        pixmap = QPixmap.fromImage(image)

        scaled = pixmap.scaled(
            self.preview.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )

        self.preview.setPixmap(scaled)

    def resizeEvent(self, event):

        super().resizeEvent(event)
        self.refresh_preview()

    def closeEvent(self, event):

        self.timer.stop()

        if self.video is not None:
            self.video.release()

        event.accept()


if __name__ == "__main__":

    app = QApplication(sys.argv)

    window = VideoToASCII()
    window.show()

    sys.exit(app.exec())
