@echo off
cd /d "%~dp0"
echo Installing EVE's optional local AI features...
echo This can take several minutes and may download large packages.
python -m pip install -r requirements-ai.txt
if errorlevel 1 (
    echo.
    echo Installation did not complete. Check the message above.
    pause
    exit /b 1
)
echo.
echo Optional AI features are ready. The CLIP model downloads once when first used.
pause
