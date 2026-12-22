from PySide6.QtWidgets import (QDialog, QFormLayout, QComboBox, QCheckBox,
                               QDialogButtonBox, QLabel)


class ExportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Exportar video ASCII')
        self.setMinimumWidth(400)
        layout = QFormLayout(self)
        self.resolution = QComboBox()
        for label, size in [('HD (1280 × 720)', (1280, 720)),
                            ('Full HD (1920 × 1080)', (1920, 1080)),
                            ('QHD (2560 × 1440)', (2560, 1440)),
                            ('4K (3840 × 2160)', (3840, 2160))]:
            self.resolution.addItem(label, size)
        self.resolution.setCurrentIndex(1)
        self.fps = QComboBox()
        for value in (24, 30, 60):
            self.fps.addItem(f'{value} FPS', value)
        self.fps.setCurrentIndex(1)
        self.quality = QComboBox()
        for label, crf in [('Estándar', 23), ('Alta', 18), ('Máxima', 12)]:
            self.quality.addItem(label, crf)
        self.quality.setCurrentIndex(1)
        self.audio = QCheckBox('Incluir audio original')
        self.audio.setChecked(True)
        layout.addRow('Formato', QLabel('MP4 (H.264)'))
        layout.addRow('Resolución', self.resolution)
        layout.addRow('Fotogramas por segundo', self.fps)
        layout.addRow('Calidad', self.quality)
        layout.addRow(self.audio)
        note = QLabel('Se conservan los ajustes visuales actuales. 4K y 60 FPS pueden tardar más; no se interpolan fotogramas.')
        note.setWordWrap(True)
        layout.addRow(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText('Exportar MP4')
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText('Cancelar')
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def options(self):
        width, height = self.resolution.currentData()
        return dict(width=width, height=height, output_fps=self.fps.currentData(),
                    crf=self.quality.currentData(), include_audio=self.audio.isChecked())
