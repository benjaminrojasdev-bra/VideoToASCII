# Ejecutar desde la raíz del proyecto: python -m PyInstaller --noconfirm VideoToASCII.spec
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

project = Path(SPECPATH)
shaders = project / 'shaders'
if not (shaders / 'ascii.vert').is_file() or not (shaders / 'ascii.frag').is_file():
    raise SystemExit('Faltan shaders/ascii.vert o shaders/ascii.frag')

analysis = Analysis(
    [str(project / 'gui.py')],
    pathex=[str(project)],
    binaries=[],
    datas=[(str(shaders), 'shaders')],
    hiddenimports=collect_submodules('OpenGL.platform') + [
        'PySide6.QtOpenGLWidgets', 'PySide6.QtMultimedia',
        'PySide6.QtOpenGL', 'OpenGL.GL.shaders',
    ],
    hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[],
    noarchive=False,
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz, analysis.scripts, [], exclude_binaries=True,
    name='VideoToASCII', debug=False, bootloader_ignore_signals=False,
    strip=False, upx=False, console=True,
)
coll = COLLECT(exe, analysis.binaries, analysis.datas,
               strip=False, upx=False, name='VideoToASCII')
