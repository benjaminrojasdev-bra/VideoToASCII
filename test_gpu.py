
import sys
import cv2

from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from PySide6.QtGui import QSurfaceFormat

from gpu_renderer import GPUASCIIRenderer


fmt = QSurfaceFormat()
fmt.setVersion(3, 3)

fmt.setProfile(
    QSurfaceFormat.OpenGLContextProfile.CoreProfile
)

QSurfaceFormat.setDefaultFormat(fmt)

app = QApplication(sys.argv)

window = GPUASCIIRenderer()

window.setWindowTitle("VideoToASCII - GPU Test")
window.resize(1100, 800)

window.ascii_width = 200
window.colored = True
window.remove_white = False

video_path = (
    Path(__file__).parent
    / "videos"
    / "prueba.mp4"
)

video = cv2.VideoCapture(str(video_path))

if not video.isOpened():
    raise RuntimeError("No se pudo abrir el video")

fps = video.get(cv2.CAP_PROP_FPS)

if fps <= 0:
    fps = 30


def next_frame():

    success, frame = video.read()

    if not success:

        video.set(cv2.CAP_PROP_POS_FRAMES, 0)

        success, frame = video.read()

    if success:
        window.set_frame(frame)


timer = QTimer()

timer.timeout.connect(next_frame)

window.show()

timer.start(max(1, round(1000 / fps)))

app.aboutToQuit.connect(video.release)

sys.exit(app.exec())
