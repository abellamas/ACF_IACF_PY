@echo off
rem Arma la aplicacion portable: dist\ACF_IACF\ACF_IACF.exe y dist\ACF_IACF.zip
rem No se instala nada en la PC donde se usa: se descomprime el .zip y se abre ACF_IACF.exe con doble clic.
rem Se arma en carpeta (onedir) y no en un solo .exe (onefile) porque el de un solo archivo tardaba
rem mas de un minuto en abrir: cada vez descomprime ~140 MB y el antivirus los revisa.
rem Uso: doble clic en este archivo, o desde la carpeta del repo:  scripts\construir_exe.bat
rem Usa el Python del entorno del repo (.venv) directamente, sin "activate": el activate.bat
rem guarda la ruta vieja del repo y terminaba usando el Python general, sin PyQt ni scipy.
cd /d "%~dp0.."
set PY=.venv\Scripts\python.exe
%PY% -m pip install -q pyinstaller
%PY% -m PyInstaller --noconfirm --clean --onedir --windowed --name ACF_IACF ^
  --add-data "data\dpa4060;data\dpa4060" ^
  --collect-submodules pyqtgraph ^
  --exclude-module pyqtgraph.examples --exclude-module pyqtgraph.opengl ^
  --exclude-module pytest --exclude-module IPython --exclude-module matplotlib ^
  scripts\acfiacf_app.py
if exist dist\ACF_IACF.zip del dist\ACF_IACF.zip
rem zip con el tar que trae Windows 10 y 11 (Compress-Archive no siempre esta disponible)
cd dist
tar -a -c -f ACF_IACF.zip ACF_IACF
cd ..
echo.
echo Listo: dist\ACF_IACF.zip  (para compartir)  y  dist\ACF_IACF\ACF_IACF.exe
