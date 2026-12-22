
import sys
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QPushButton,
    QSlider,
    QLabel,
    QFileDialog
)
from pathlib import Path
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QPushButton,
    QSlider,
    QLabel
)

from PySide6.QtCore import Qt

from audio_player import AudioPlayer


app = QApplication(sys.argv)

window = QWidget()
window.setWindowTitle("VideoToASCII - Audio Test")
window.resize(400, 220)

layout = QVBoxLayout(window)

audio = AudioPlayer(window)



label = QLabel("Prueba de audio")
layout.addWidget(label)
def select_video():

    path, _ = QFileDialog.getOpenFileName(
        window,
        "Seleccionar video",
        str(Path(__file__).parent / "videos"),
        "Videos (*.mp4 *.avi *.mov *.mkv *.webm)"
    )

    if path:
        audio.load(path)
        label.setText(Path(path).name)


open_button = QPushButton("Seleccionar video")
open_button.clicked.connect(select_video)

layout.addWidget(open_button)
play_button = QPushButton("Reproducir")
play_button.clicked.connect(audio.play)

pause_button = QPushButton("Pausar")
pause_button.clicked.connect(audio.pause)

stop_button = QPushButton("Detener")
stop_button.clicked.connect(audio.stop)

layout.addWidget(play_button)
layout.addWidget(pause_button)
layout.addWidget(stop_button)

volume = QSlider(Qt.Orientation.Horizontal)
volume.setRange(0, 100)
volume.setValue(70)

volume.valueChanged.connect(audio.set_volume)

layout.addWidget(QLabel("Volumen"))
layout.addWidget(volume)

audio.player.errorOccurred.connect(
    lambda error, message: label.setText(message)
)

app.aboutToQuit.connect(audio.stop)

window.show()

sys.exit(app.exec())
