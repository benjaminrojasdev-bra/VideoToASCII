
import cv2
import time

from pathlib import Path
from rich.live import Live
from rich.console import Console
from converter import frame_to_ascii

VIDEO_PATH = Path(__file__).parent / "videos" / "prueba.mp4"

ASCII_WIDTH = 100
COLORED = True
LOOP = True

def main():
    console = Console(color_system="truecolor")
    video = cv2.VideoCapture(str(VIDEO_PATH))

    if not video.isOpened():
        print("Error: no se pudo abrir el video.")
        return

    fps = video.get(cv2.CAP_PROP_FPS)

    if fps <= 0:
        fps = 30

    delay = 1 / fps

    try:
        with Live(
            console=console,
            screen=True,
            auto_refresh=False
        ) as live:

            while True:
                start = time.perf_counter()

                success, frame = video.read()

                if not success:
                    if LOOP:
                        video.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        success, frame = video.read()

                    if not success:
                        break

                height, width = frame.shape[:2]

                max_width = int(
                    (console.height - 1) * 2 * width / height
                )

                ascii_width = max(
                    1,
                    min(
                        ASCII_WIDTH,
                        console.width - 1,
                        max_width
                    )
                )

                ascii_frame = frame_to_ascii(
                    frame,
                    width=ascii_width,
                    colored=COLORED
                )

                live.update(ascii_frame, refresh=True)

                elapsed = time.perf_counter() - start
                time.sleep(max(0, delay - elapsed))

    except KeyboardInterrupt:
        pass

    finally:
        video.release()

if __name__ == "__main__":
    main()
