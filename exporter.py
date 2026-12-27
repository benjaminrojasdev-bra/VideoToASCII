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

    def __init__(self, source, destination, settings, parent=None, *, width=1920, height=1080, output_fps=30, crf=18, include_audio=True, output_format="mp4"):
        super().__init__(parent)
        self.source = str(source)
        self.destination = Path(destination)
        self.settings = settings
        self.width, self.height = width, height
        self.output_fps, self.crf = output_fps, crf
        self.include_audio = include_audio and output_format == "mp4"
        self.output_format = output_format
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
        if self.done:
            return
        try:
            if not shutil.which('ffmpeg'):
                raise RuntimeError('FFmpeg no está disponible en PATH.')
            self.cap = cv2.VideoCapture(self.source)
            fps = self.cap.get(cv2.CAP_PROP_FPS)
            count = self.cap.get(cv2.CAP_PROP_FRAME_COUNT)
            if not self.cap.isOpened() or not math.isfinite(fps) or fps <= 0 or count <= 0:
                raise RuntimeError('No se pudo determinar la duración del video.')
            self.fps = fps
            self.total = max(1, round(count * self.output_fps / fps))
            self.temp = tempfile.TemporaryDirectory(dir=self.destination.parent)
            self.output = Path(self.temp.name) / ('export.' + self.output_format)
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
            self.fbo = QOpenGLFramebufferObject(self.width, self.height)
            if not self.fbo.isValid():
                raise RuntimeError('Framebuffer de exportación no disponible.')
            self.context.doneCurrent()
            self.process = subprocess.Popen([
                'ffmpeg', '-hide_banner', '-loglevel', 'error', '-y',
                '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{self.width}x{self.height}', '-r', str(self.output_fps), '-i', '-',
                *(['-i', self.source] if self.include_audio else []),
                '-map', '0:v:0', *(['-map', '1:a:0?'] if self.include_audio else ['-an']),
                *(['-c:v', 'gif', '-loop', '0'] if self.output_format == 'gif' else ['-c:v', 'libx264', '-preset', 'fast', '-crf', str(self.crf), '-pix_fmt', 'yuv420p']),
                *(['-c:a', 'aac', '-b:a', '192k'] if self.include_audio else []), '-t', str(self.total / self.output_fps),
                *(['-movflags', '+faststart'] if self.output_format == 'mp4' else []), str(self.output)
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
                    raise RuntimeError('FFmpeg no pudo finalizar la exportación.')
                self.output.replace(self.destination)
                self.cleanup()
                self.finished.emit(str(self.destination))
                return
            target = int(self.index * self.fps / self.output_fps)
            while self.source_index < target and not self.source_ended:
                ok, frame = self.cap.read()
                if not ok:
                    remaining = self.total - self.index
                    if self.frame is None or remaining > self.output_fps:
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
                self.renderer.draw_frame(self.width, self.height)
                glPixelStorei(GL_PACK_ALIGNMENT, 1)
                raw = glReadPixels(0, 0, self.width, self.height, GL_RGB, GL_UNSIGNED_BYTE)
                data = np.frombuffer(raw, dtype=np.uint8).reshape(self.height, self.width, 3)[::-1].tobytes()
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
