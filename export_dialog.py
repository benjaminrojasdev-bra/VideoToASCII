from PySide6.QtWidgets import QDialog, QFormLayout, QComboBox, QCheckBox, QDialogButtonBox, QLabel

class ExportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Exportar video ASCII')
        layout = QFormLayout(self)
        self.format = QComboBox()
        self.format.addItem('MP4 (H.264)', 'mp4')
        self.format.addItem('GIF (sin audio)', 'gif')
        self.resolution = QComboBox()
        for label, value in [('720p (1280 × 720)', (1280, 720)), ('1080p (1920 × 1080)', (1920, 1080)), ('1440p (2560 × 1440)', (2560, 1440)), ('4K (3840 × 2160)', (3840, 2160))]:
            self.resolution.addItem(label, value)
        self.resolution.setCurrentIndex(1)
        self.fps = QComboBox()
        for value in (15, 24, 30, 60): self.fps.addItem(f'{value} FPS', value)
        self.fps.setCurrentIndex(2)
        self.quality = QComboBox()
        for label, value in [('Estándar', 23), ('Alta', 18), ('Máxima', 12)]: self.quality.addItem(label, value)
        self.quality.setCurrentIndex(1)
        self.audio = QCheckBox('Incluir audio original')
        self.audio.setChecked(True)
        layout.addRow('Formato', self.format)
        layout.addRow('Resolución', self.resolution)
        layout.addRow('FPS', self.fps)
        layout.addRow('Calidad MP4', self.quality)
        layout.addRow(self.audio)
        note = QLabel('Los GIF no tienen audio y pueden ocupar mucho espacio.')
        note.setWordWrap(True)
        layout.addRow(note)
        self.format.currentIndexChanged.connect(self.update_format)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self.update_format()
    def update_format(self):
        mp4 = self.format.currentData() == 'mp4'
        self.audio.setEnabled(mp4)
        self.quality.setEnabled(mp4)
    def options(self):
        width, height = self.resolution.currentData()
        return dict(width=width, height=height, output_fps=self.fps.currentData(), crf=self.quality.currentData(), include_audio=self.audio.isChecked() and self.format.currentData() == 'mp4', output_format=self.format.currentData())
