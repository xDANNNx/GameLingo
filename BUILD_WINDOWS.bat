@echo off
setlocal
cd /d "%~dp0"
py -3.11 -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --clean --windowed --name GameLingo --collect-all rapidocr_onnxruntime --collect-all UnityPy app.py
echo.
echo Build output: dist\GameLingo\GameLingo.exe
pause
