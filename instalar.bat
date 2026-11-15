@echo off
rem LectorLocal: instalacion con doble clic. Hace lo mismo que "python instalar.py".
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 instalar.py
    goto fin
)
where python >nul 2>nul
if not errorlevel 1 (
    python instalar.py
    goto fin
)
echo No encuentro Python. Instalalo desde https://www.python.org/downloads/ y vuelve a probar.
:fin
echo.
pause
