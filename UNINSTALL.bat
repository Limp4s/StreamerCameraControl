@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "FR="
findstr /i /r /c:"language.*fr" "%~dp0config.json" >nul 2>nul && set "FR=1"
title Streamer Camera Control
set "APP=%~dp0"
cd /d "%~dp0.." || exit /b 1
if not exist "%APP%tools\uninstall.py" goto missing
py -3.12 -V >nul 2>&1 && goto py312
py -3.11 -V >nul 2>&1 && goto py311
set "EXE=%APP%.venv\Scripts\python.exe"
if exist "%EXE%" goto run
set "EXE=python"
python -V >nul 2>&1 && goto run
:missing
if defined FR echo Streamer Camera Control - le fichier tools\uninstall.py et Python 3.11 ou 3.12 sont requis.
if not defined FR echo Streamer Camera Control - check tools\uninstall.py and Python 3.11 or 3.12.
pause
exit /b 1
:py312
(py -3.12 -I -B "%APP%tools\uninstall.py" & exit /b)
:py311
(py -3.11 -I -B "%APP%tools\uninstall.py" & exit /b)
:run
("%EXE%" -I -B "%APP%tools\uninstall.py" & exit /b)
