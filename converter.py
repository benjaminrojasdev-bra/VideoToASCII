
import cv2
import numpy as np

ASCII_CHARS = " .:-=+*#%@"

def frame_to_ascii(frame, width=100):
    height_original, width_original = frame.shape[:2]

    aspect_ratio = height_original / width_original
    height = max(1, int(width * aspect_ratio * 0.5))

    resized = cv2.resize(frame, (width, height))

    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

    indices = (
        gray.astype(np.float32) / 255
        * (len(ASCII_CHARS) - 1)
    ).astype(int)

    ascii_frame = "\n".join(
        "".join(ASCII_CHARS[pixel] for pixel in row)
        for row in indices
    )

    return ascii_frame
