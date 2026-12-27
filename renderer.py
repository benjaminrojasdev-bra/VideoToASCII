
import cv2
import numpy as np

from PySide6.QtGui import (
    QImage,
    QPainter,
    QFont,
    QFontMetrics,
    QColor
)

from ascii_styles import (DEFAULT_CUSTOM, MATRIX_RGB, atlas_key, geometric_mask, ramp_indices)


class ASCIIRenderer:

    def __init__(self, font_size=12):

        self.font = QFont("Consolas")
        self.font.setBold(True)
        self.font.setKerning(False)
        self.font.setHintingPreference(
            QFont.HintingPreference.PreferFullHinting
            )
        self.font.setPixelSize(font_size)

        metrics = QFontMetrics(self.font)

        self.char_width = max(
            1, metrics.horizontalAdvance("M")
        )

        self.char_height = metrics.height()
        self.ascent = metrics.ascent()

        self.style = "classic"
        self.custom_chars = DEFAULT_CUSTOM
        self._atlas_key = None
        self.ensure_atlas()

    def ensure_atlas(self):
        key = atlas_key(self.style, self.custom_chars)
        if key != self._atlas_key:
            self.atlas = self.create_atlas(key[1])
            self._atlas_key = key

    def create_atlas(self, chars):

        glyphs = []

        for char in chars:

            mask = geometric_mask(char, self.char_width, self.char_height)
            if mask is not None:
                glyphs.append(mask)
                continue

            image = QImage(
                self.char_width,
                self.char_height,
                QImage.Format.Format_RGB32
            )

            image.fill(QColor("black"))

            painter = QPainter(image)
            painter.setFont(self.font)
            painter.setPen(QColor("white"))

            painter.drawText(
                0,
                self.ascent,
                char
            )

            painter.end()

            image = image.convertToFormat(
                QImage.Format.Format_Grayscale8
            )

            pixels = np.frombuffer(
                image.constBits(),
                dtype=np.uint8
            )

            pixels = pixels.reshape(
                self.char_height,
                image.bytesPerLine()
            )

            glyphs.append(
                pixels[:, :self.char_width].copy()
            )

        return np.array(glyphs, dtype=np.uint8)

    def render(self, frame, width=100, colored=True):

        self.ensure_atlas()
        original_height, original_width = frame.shape[:2]

        height = max(
            1,
            int(
                width
                * original_height / original_width
                * self.char_width / self.char_height
            )
        )

        resized = cv2.resize(
            frame,
            (width, height),
            interpolation=cv2.INTER_AREA
        )

        gray = cv2.cvtColor(
            resized,
            cv2.COLOR_BGR2GRAY
        )

        if self.style == "word":
            indices = np.broadcast_to(np.arange(width) % len(self.atlas), (height, width))
        else:
            indices = ramp_indices(gray, len(self.atlas), self.style == "classic")

        masks = self.atlas[indices]
        if self.style == "word" and not colored:
            masks = (masks.astype(np.uint16) * gray[:, :, None, None] // 255).astype(np.uint8)

        if colored:

            colors = cv2.cvtColor(
                resized,
                cv2.COLOR_BGR2RGB
            )

            pixels = (
                masks[..., None].astype(np.uint16)
                * colors[:, :, None, None, :]
                // 255
            ).astype(np.uint8)

        elif self.style == "matrix":
            pixels = (masks[..., None].astype(np.uint16)
                      * np.array(MATRIX_RGB, dtype=np.uint16) // 255).astype(np.uint8)

        else:

            pixels = np.repeat(
                masks[..., None],
                3,
                axis=-1
            )

        pixels = pixels.transpose(
            0, 2, 1, 3, 4
        ).reshape(
            height * self.char_height,
            width * self.char_width,
            3
        )

        pixels = np.ascontiguousarray(pixels)

        h, w, channels = pixels.shape

        image = QImage(
            pixels.data,
            w,
            h,
            w * channels,
            QImage.Format.Format_RGB888
        )

        return image.copy()
