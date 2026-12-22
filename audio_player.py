
from pathlib import Path

from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import (
    QMediaPlayer,
    QAudioOutput
)


class AudioPlayer(QObject):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.player = QMediaPlayer(self)
        self.output = QAudioOutput(self)

        self.player.setAudioOutput(self.output)

        self.output.setVolume(0.7)

    def load(self, path):

        self.player.stop()

        self.player.setSource(
            QUrl.fromLocalFile(
                str(Path(path).resolve())
            )
        )

    def play(self):
        self.player.play()

    def pause(self):
        self.player.pause()

    def stop(self):
        self.player.stop()

    def seek(self, seconds):

        self.player.setPosition(
            max(0, int(seconds * 1000))
        )

    def position(self):

        return self.player.position() / 1000.0

    def duration(self):

        return self.player.duration() / 1000.0

    def set_volume(self, value):

        volume = max(0.0, min(1.0, value / 100))

        self.output.setVolume(volume)

    def set_muted(self, muted):

        self.output.setMuted(muted)

    def set_speed(self, speed):

        self.player.setPlaybackRate(speed)

    def has_audio(self):

        return self.player.hasAudio()
