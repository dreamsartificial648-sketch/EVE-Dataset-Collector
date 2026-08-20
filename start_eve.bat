@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul
if errorlevel 1 (
    echo Python was not found. Install Python 3.10 or newer, then try again.
    pause
    exit /b 1
)
python -c "import PIL" >nul 2>nul
if errorlevel 1 (
    echo EVE needs Pillow once before it can start.
    echo Run: python -m pip install -r requirements.txt
    pause
    exit /b 1
)
start "EVE Dataset Manager" pythonw main.py
