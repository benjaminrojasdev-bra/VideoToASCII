"""Export at original playback speed using the existing GPU shader."""
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QOpenGLContext, QOffscreenSurface, QSurfaceFormat
from PySide6.QtOpenGL import QOpenGLFramebufferObject
from OpenGL.GL import glReadPixels, GL_RGB, GL_UNSIGNED_BYTE, glPixelStorei, GL_PACK_ALIGNMENT
import numpy as np
from gpu_renderer import GPUASCIIRenderer


class VideoExporter(QObject):
    progress = Signal(int)
    finished = Signal(str)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, source, destination, settings, parent=None):
        super().__init__(parent)
        self.source = str(source)
        self.destination = Path(destination)
        self.settings = settings
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)
        self.cap = self.process = self.context = self.surface = self.fbo = self.renderer = None
        self.temp = self.log = None
        self.index = 0
        self.source_index = -1
        self.frame = None
        self.source_ended = False
        self.done = False
        self.phase = 'render'

    def start(self):
        try:
            if not shutil.which('ffmpeg'):
                raise RuntimeError('FFmpeg no está disponible en PATH.')
            self.cap = cv2.VideoCapture(self.source)
            fps = self.cap.get(cv2.CAP_PROP_FPS)
            count = self.cap.get(cv2.CAP_PROP_FRAME_COUNT)
            if not self.cap.isOpened() or not math.isfinite(fps) or fps <= 0 or count <= 0:
                raise RuntimeError('No se pudo determinar la duración del video.')
            self.fps = fps
            self.total = max(1, round(count * 30 / fps))
            self.temp = tempfile.TemporaryDirectory(dir=self.destination.parent)
            self.output = Path(self.temp.name) / 'export.mp4'
            self.log = open(Path(self.temp.name) / 'ffmpeg.log', 'w+b')
            self.context = QOpenGLContext()
            self.context.setFormat(QSurfaceFormat.defaultFormat())
            if not self.context.create():
                raise RuntimeError('No se pudo crear el contexto OpenGL.')
            self.surface = QOffscreenSurface()
            self.surface.setFormat(self.context.format())
            self.surface.create()
            self.renderer = GPUASCIIRenderer()
            for key, value in self.settings.items():
                setattr(self.renderer, key, value)
            if not self.context.makeCurrent(self.surface):
                raise RuntimeError('No se pudo activar OpenGL para exportar.')
            self.renderer.initializeGL()
            self.fbo = QOpenGLFramebufferObject(1920, 1080)
            if not self.fbo.isValid():
                raise RuntimeError('Framebuffer Full HD no disponible.')
            self.context.doneCurrent()
            self.process = subprocess.Popen([
                'ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
                '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1920x1080', '-r', '30', '-i', '-',
                '-i', self.source, '-map', '0:v:0', '-map', '1:a:0?',
                '-c:v', 'libx264', '-preset', 'fast', '-crf', '18', '-pix_fmt', 'yuv420p',
                '-c:a', 'aac', '-b:a', '192k', '-t', str(self.total / 30),
                '-movflags', '+faststart', str(self.output)
            ], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self.log,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            self.timer.start(1)
        except Exception as exc:
            self.abort(str(exc))

    def step(self):
        try:
            if self.phase == 'finish':
                code = self.process.poll()
                if code is None:
                    return
                if code != 0:
                    raise RuntimeError('FFmpeg no pudo finalizar el MP4.')
                self.output.replace(self.destination)
                self.cleanup()
                self.finished.emit(str(self.destination))
                return
            target = int(self.index * self.fps / 30)
            while self.source_index < target and not self.source_ended:
                ok, frame = self.cap.read()
                if not ok:
                    remaining = self.total - self.index
                    if self.frame is None or remaining > 30:
                        raise RuntimeError('El video terminó antes de la duración indicada.')
                    # Allow up to one second of metadata discrepancy at EOF.
                    self.source_ended = True
                    break
                self.frame = frame
                self.source_index += 1
            if not self.context.makeCurrent(self.surface):
                raise RuntimeError('Se perdió el contexto OpenGL.')
            try:
                self.fbo.bind()
                self.renderer.pending_frame = self.frame
                self.renderer.draw_frame(1920, 1080)
                glPixelStorei(GL_PACK_ALIGNMENT, 1)
                raw = glReadPixels(0, 0, 1920, 1080, GL_RGB, GL_UNSIGNED_BYTE)
                data = np.frombuffer(raw, dtype=np.uint8).reshape(1080, 1920, 3)[::-1].tobytes()
            finally:
                self.fbo.release()
                self.context.doneCurrent()
            self.process.stdin.write(data)
            self.index += 1
            self.progress.emit(min(99, int(self.index * 100 / self.total)))
            if self.index >= self.total:
                self.process.stdin.close()
                self.phase = 'finish'
        except Exception as exc:
            self.abort(str(exc))

    def abort(self, message):
        if self.log:
            self.log.seek(0)
            details = self.log.read().decode('utf-8', errors='replace').strip()
            if details:
                message += '\n' + details[-1500:]
        self.cleanup()
        self.failed.emit(message)

    def cancel(self):
        if not self.done:
            self.cleanup()
            self.cancelled.emit()

    def cleanup(self):
        self.done = True
        self.timer.stop()
        if self.process:
            if self.process.poll() is None:
                self.process.kill()
            self.process.wait()
            if self.process.stdin and not self.process.stdin.closed:
                try:
                    self.process.stdin.close()
                except OSError:
                    pass
        if self.cap:
            self.cap.release()
        if self.context and self.surface and self.context.makeCurrent(self.surface):
            self.fbo = None
            self.context.doneCurrent()
        if self.renderer:
            self.renderer.deleteLater()
        if self.log:
            self.log.close()
        if self.temp:
            self.temp.cleanup()
