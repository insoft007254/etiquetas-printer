@echo off
:: SPDX-License-Identifier: GPL-3.0-only
setlocal
cd /d "%~dp0"

python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

python -m pip install "pyinstaller>=6.10,<7"
if errorlevel 1 exit /b 1

python -m PyInstaller --noconfirm --clean --onefile --windowed --name EtiquetasPrinters-1.2.3 --distpath dist --workpath build-1.2.3 --specpath build-1.2.3 agent.py
if errorlevel 1 exit /b 1

echo.
echo Ejecutable creado: %~dp0dist\EtiquetasPrinters-1.2.3.exe
