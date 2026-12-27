"""Character ramps shared by the desktop CPU and GPU renderers."""
import numpy as np

CLASSIC_CHARS = " .:-=+*#%@"
DEFAULT_CUSTOM = ".:oO0#@"
STYLE_LABELS = (
    ("classic", "Clásico"),
    ("binary", "Binario"),
    ("matrix", "Matrix"),
    ("blocks", "Bloques"),
    ("braille", "Braille"),
    ("custom", "Personalizado"),
    ("word", "Palabra repetida"),
)
RAMPS = {
    "classic": CLASSIC_CHARS,
    "binary": " 10",
    "matrix": " 1ilI7rJtLvcxzY2kF3s5a4u6C9nheoqp8d0bARHDUXGZKMNW",
    "blocks": " ░▒▓█",
    "braille": " ⠁⠉⠋⠛⠟⠿⡿⣿",
}
MATRIX_RGB = (38, 255, 89)


def resolve_characters(style="classic", custom=DEFAULT_CUSTOM):
    """Custom text is a light-to-dark-density ramp, with an implicit blank."""
    if style == "word":
        return "".join(c for c in str(custom) if 33 <= ord(c) <= 126)[:64] or "gato"
    if style != "custom":
        return RAMPS.get(style, CLASSIC_CHARS)
    chars = "".join(dict.fromkeys(c for c in str(custom) if 33 <= ord(c) <= 126))
    return " " + (chars[:64] or DEFAULT_CUSTOM)


def atlas_key(style, custom):
    return style, resolve_characters(style, custom)


def ramp_indices(gray, count, classic):
    """Keep the original classic ramp; quantize other ramps to nearest level."""
    values = gray.astype(np.uint32) * (count - 1)
    if classic:
        return values // 255
    return (2 * values + 255) // 510


def geometric_mask(char, width, height):
    """Rasterize block and Braille glyphs without relying on font coverage.

    Return None for normal text characters, which Qt will rasterize.
    """
    if char in "░▒▓█":
        if char == "█":
            return np.full((height, width), 255, dtype=np.uint8)
        y, x = np.indices((height, width))
        # Match the familiar 25%, 50%, 75% shaded block patterns.
        tile = np.array([[0, 2], [3, 1]])
        threshold = "░▒▓".index(char) + 1
        return ((tile[y % 2, x % 2] < threshold) * 255).astype(np.uint8)
    if 0x2800 <= ord(char) <= 0x28FF:
        bits = ord(char) - 0x2800
        y, x = np.indices((height, width), dtype=np.float32)
        radius = min(width / 5.0, height / 10.0)
        dots = np.zeros((height, width), dtype=np.float32)
        for bit, (col, row) in enumerate(((0, 0), (0, 1), (0, 2),
                                           (1, 0), (1, 1), (1, 2),
                                           (0, 3), (1, 3))):
            if bits & (1 << bit):
                cx = (col + 0.5) * width / 2
                cy = (row + 0.5) * height / 4
                distance = np.hypot(x + 0.5 - cx, y + 0.5 - cy)
                dots = np.maximum(dots, np.clip(radius + 0.5 - distance, 0, 1))
        return np.rint(dots * 255).astype(np.uint8)
    return None
