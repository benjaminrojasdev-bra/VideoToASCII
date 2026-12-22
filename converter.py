
import cv2
import numpy as np
from rich.text import Text

ASCII_CHARS = " .:-=+*#%@"

def frame_to_ascii(frame, width=100, colored=True):
    height_original, width_original = frame.shape[:2]

    aspect_ratio = height_original / width_original
    height = max(1, int(width * aspect_ratio * 0.5))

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

    ascii_frame = Text()

    for y in range(height):
        for x in range(width):
            char = ASCII_CHARS[indices[y, x]]

            if colored:
                r, g, b = rgb[y, x]

                ascii_frame.append(
                    char,
                    style=f"rgb({r},{g},{b})"
                )
            else:
                ascii_frame.append(char, style="white")

        if y < height - 1:
            ascii_frame.append("\n")

    return ascii_frame
