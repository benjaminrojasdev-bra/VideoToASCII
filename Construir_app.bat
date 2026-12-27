@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo No se encontro .venv. Crea el entorno virtual y instala requirements.txt primero.
  pause
  exit /b 1
)
if not exist "gui.py" (
  echo Copia este archivo a la carpeta principal del proyecto.
  pause
  exit /b 1
)
if not exist "audio_player.py" (
  echo Falta audio_player.py en la carpeta del proyecto.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
  echo Instalando PyInstaller en el entorno del proyecto...
  ".venv\Scripts\python.exe" -m pip install pyinstaller
  if errorlevel 1 (
    echo No se pudo instalar PyInstaller. Revisa el mensaje anterior.
    pause
    exit /b 1
  )
)
".venv\Scripts\python.exe" -m PyInstaller --noconfirm VideoToASCII.spec
if errorlevel 1 (
  echo Fallo la compilacion. Revisa el mensaje anterior.
  pause
  exit /b 1
)
where ffmpeg >nul 2>&1
if errorlevel 1 (
  echo FFmpeg no esta en PATH. La exportacion necesita FFmpeg en el PC de destino.
) else (
  echo FFmpeg detectado en este PC. No se incluye en la carpeta generada.
)
echo App creada en dist\VideoToASCII\VideoToASCII.exe
pause
