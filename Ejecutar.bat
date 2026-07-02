@echo off
cd /d "%~dp0"

rem Lanzador del launcher de Python en modo ventana (sin consola)
where py >nul 2>&1
if %errorlevel%==0 (
    start "" /B py -w main.py
    exit /b
)

where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" /B pythonw main.py
    exit /b
)

echo No se encontro Python instalado. Instala Python 3 desde python.org.
pause
