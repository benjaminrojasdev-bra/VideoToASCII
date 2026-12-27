
from pathlib import Path

import cv2
import numpy as np

from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtGui import QPainter, QImage, QFont, QFontMetrics, QColor

from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader

from ascii_styles import DEFAULT_CUSTOM, atlas_key, geometric_mask


class GPUASCIIRenderer(QOpenGLWidget):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.frame = None
        self.pending_frame = None

        self.ascii_width = 100
        self.colored = True
        self.remove_white = False
        self.glow = 0.0
        self.remove_black = False
        self.white_threshold = 0.90
        self.black_threshold = 0.10

        self.brightness = 1.0
        self.contrast = 1.0
        self.saturation = 1.0
        self.zoom = 1.0
        self.fit_mode = "fit"

        self.style = "classic"
        self.custom_chars = DEFAULT_CUSTOM
        self._atlas_key = None
        self.program = None

        self.setMinimumSize(400, 350)

    def create_atlas(self, chars):

        font = QFont("Consolas")
        font.setPixelSize(32)
        font.setBold(True)
        font.setKerning(False)

        metrics = QFontMetrics(font)

        self.char_width = max(
            1, metrics.horizontalAdvance("M")
        )

        self.char_height = metrics.height()

        image = QImage(
            self.char_width * len(chars),
            self.char_height,
            QImage.Format.Format_RGB32
        )

        image.fill(QColor("black"))

        painter = QPainter(image)
        painter.setFont(font)
        painter.setPen(QColor("white"))

        for i, char in enumerate(chars):
            if char in "░▒▓█" or 0x2800 <= ord(char) <= 0x28FF:
                continue
            painter.drawText(
                i * self.char_width,
                metrics.ascent(),
                char
            )

        painter.end()

        image = image.convertToFormat(
            QImage.Format.Format_Grayscale8
        )

        pixels = np.frombuffer(
            image.constBits(),
            dtype=np.uint8
        ).reshape(
            image.height(),
            image.bytesPerLine()
        )

        # Own the memory after the temporary QImage is destroyed.
        atlas = pixels[:, :image.width()].copy(order="C")
        for i, char in enumerate(chars):
            mask = geometric_mask(char, self.char_width, self.char_height)
            if mask is not None:
                atlas[:, i * self.char_width:(i + 1) * self.char_width] = mask
        return atlas

    def initializeGL(self):

        glClearColor(0, 0, 0, 1)

        shader_path = Path(__file__).parent / "shaders"

        vertex_source = (
            shader_path / "ascii.vert"
        ).read_text(encoding="utf-8")

        fragment_source = (
            shader_path / "ascii.frag"
        ).read_text(encoding="utf-8")

        self.program = compileProgram(
            compileShader(
                vertex_source,
                GL_VERTEX_SHADER
            ),
            compileShader(
                fragment_source,
                GL_FRAGMENT_SHADER
            )
        )

        vertices = np.array([
            -1, -1, 0, 1,
             1, -1, 1, 1,
             1,  1, 1, 0,
            -1, -1, 0, 1,
             1,  1, 1, 0,
            -1,  1, 0, 0
        ], dtype=np.float32)

        self.vao = glGenVertexArrays(1)
        self.vbo = glGenBuffers(1)

        glBindVertexArray(self.vao)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo)

        glBufferData(
            GL_ARRAY_BUFFER,
            vertices.nbytes,
            vertices,
            GL_STATIC_DRAW
        )

        glEnableVertexAttribArray(0)

        glVertexAttribPointer(
            0, 2, GL_FLOAT, GL_FALSE,
            16, None
        )

        glEnableVertexAttribArray(1)

        import ctypes

        glVertexAttribPointer(
            1, 2, GL_FLOAT, GL_FALSE,
            16, ctypes.c_void_p(8)
        )

        self.video_texture = glGenTextures(1)
        self.atlas_texture = glGenTextures(1)

        glPixelStorei(GL_UNPACK_ALIGNMENT, 1)

        glBindTexture(
            GL_TEXTURE_2D,
            self.video_texture
        )

        self.configure_texture(GL_LINEAR)

        self._atlas_key = None
        self.ensure_atlas()

        glBindVertexArray(0)

    def ensure_atlas(self):
        # Called only with the preview or export OpenGL context current.
        key = atlas_key(self.style, self.custom_chars)
        if key == self._atlas_key:
            return
        atlas = self.create_atlas(key[1])
        glActiveTexture(GL_TEXTURE1)
        glBindTexture(GL_TEXTURE_2D, self.atlas_texture)
        self.configure_texture(GL_LINEAR)
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
        glTexImage2D(
            GL_TEXTURE_2D,
            0,
            GL_R8,
            atlas.shape[1],
            atlas.shape[0],
            0,
            GL_RED,
            GL_UNSIGNED_BYTE,
            atlas
        )

        self._atlas_key = key

    def configure_texture(self, filtering):

        glTexParameteri(
            GL_TEXTURE_2D,
            GL_TEXTURE_MIN_FILTER,
            filtering
        )

        glTexParameteri(
            GL_TEXTURE_2D,
            GL_TEXTURE_MAG_FILTER,
            filtering
        )

        glTexParameteri(
            GL_TEXTURE_2D,
            GL_TEXTURE_WRAP_S,
            GL_CLAMP_TO_EDGE
        )

        glTexParameteri(
            GL_TEXTURE_2D,
            GL_TEXTURE_WRAP_T,
            GL_CLAMP_TO_EDGE
        )

    def set_frame(self, frame):

        self.pending_frame = frame
        self.update()

    def paintGL(self):
        dpr = self.devicePixelRatioF()
        self.draw_frame(round(self.width() * dpr), round(self.height() * dpr))

    def draw_frame(self, screen_w, screen_h):

        glClear(GL_COLOR_BUFFER_BIT)

        if self.program is None:
            return

        self.ensure_atlas()

        if self.pending_frame is not None:

            self.frame = cv2.cvtColor(
                self.pending_frame,
                cv2.COLOR_BGR2RGB
            )

            self.pending_frame = None

            h, w = self.frame.shape[:2]

            glActiveTexture(GL_TEXTURE0)

            glBindTexture(
                GL_TEXTURE_2D,
                self.video_texture
            )

            glTexImage2D(
                GL_TEXTURE_2D,
                0,
                GL_RGB8,
                w,
                h,
                0,
                GL_RGB,
                GL_UNSIGNED_BYTE,
                self.frame
            )

        if self.frame is None:
            return

        h, w = self.frame.shape[:2]

        columns = max(1, self.ascii_width)

        rows = max(
            1,
            round(
                columns * h / w
                * self.char_width / self.char_height
            )
        )


        aspect = (
            columns * self.char_width
            / (rows * self.char_height)
        )

        if self.fit_mode == "fill":

            draw_w = max(
                screen_w,
                round(screen_h * aspect)
            )

            draw_h = round(draw_w / aspect)

        elif self.fit_mode == "stretch":

            draw_w = screen_w
            draw_h = screen_h

        else:

            draw_w = min(
                screen_w,
                round(screen_h * aspect)
            )

            draw_h = round(draw_w / aspect)

        draw_w = max(1, round(draw_w * self.zoom))
        draw_h = max(1, round(draw_h * self.zoom))

        glViewport(
            (screen_w - draw_w) // 2,
            (screen_h - draw_h) // 2,
            draw_w,
            draw_h
        )

        glUseProgram(self.program)

        glActiveTexture(GL_TEXTURE0)
        glBindTexture(
            GL_TEXTURE_2D,
            self.video_texture
        )

        glActiveTexture(GL_TEXTURE1)
        glBindTexture(
            GL_TEXTURE_2D,
            self.atlas_texture
        )

        def uniform(name):
            return glGetUniformLocation(
                self.program, name
            )

        glUniform1i(uniform("videoTexture"), 0)
        glUniform1i(uniform("glyphAtlas"), 1)

        glUniform2f(
            uniform("gridSize"),
            columns,
            rows
        )

        glUniform1f(
            uniform("glyphCount"),
            len(self._atlas_key[1])
        )

        glUniform1i(uniform("classicRamp"), int(self.style == "classic"))
        glUniform1i(uniform("matrixStyle"), int(self.style == "matrix"))
        glUniform1i(uniform("wordStyle"), int(self.style == "word"))

        glUniform1i(
            uniform("colored"),
            int(self.colored)
        )

        glUniform1i(
            uniform("removeWhite"),
            int(self.remove_white)
        )

        glUniform1f(uniform("glowAmount"), self.glow)
        glUniform1i(uniform("removeBlack"), int(self.remove_black))
        glUniform1f(uniform("whiteThreshold"), self.white_threshold)
        glUniform1f(uniform("blackThreshold"), self.black_threshold)

        glUniform1f(
            uniform("brightness"),
            self.brightness
        )

        glUniform1f(
            uniform("contrast"),
            self.contrast
        )

        glUniform1f(
            uniform("saturation"),
            self.saturation
        )

        glBindVertexArray(self.vao)

        glDrawArrays(GL_TRIANGLES, 0, 6)

        glBindVertexArray(0)
        glUseProgram(0)
