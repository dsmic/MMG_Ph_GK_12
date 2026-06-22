@echo off
echo ============================================================
echo  PhotEx - Build Script
echo  Erstellt eine standalone .exe aus camera_app.py
echo ============================================================
echo.

:: Pruefen ob Python vorhanden
python --version >nul 2>&1
if errorlevel 1 (
    echo [FEHLER] Python nicht gefunden!
    echo         Bitte Python 3.10+ von https://python.org installieren.
    pause
    exit /b 1
)

echo [1/3] Installiere Abhaengigkeiten...
pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo [FEHLER] Installation der Abhaengigkeiten fehlgeschlagen.
    pause
    exit /b 1
)

echo [2/3] Baue .exe mit PyInstaller...
python -m PyInstaller ^
    --onefile ^
    --windowed ^
    --name "PhotEx" ^
    camera_app.py

if errorlevel 1 (
    echo [FEHLER] Build fehlgeschlagen.
    pause
    exit /b 1
)

echo.
echo [3/3] Fertig!
echo         Die Datei liegt unter:  dist\PhotEx.exe
echo.
echo Einfach dist\PhotEx.exe doppelklicken um das Programm zu starten.
echo ============================================================
pause
