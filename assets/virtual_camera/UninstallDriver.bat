@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "FR="
findstr /i /r /c:"language.*fr" "%~dp0..\..\config.json" >nul 2>nul && set "FR=1"
cd /d "%~dp0..\.."
if exist ".venv\Scripts\python.exe" goto venv
py -3.12 -c "import sys" >nul 2>&1 && goto python312
py -3.11 -c "import sys" >nul 2>&1 && goto python311
if defined FR echo Python 3.12 ou 3.11 est requis.
if not defined FR echo Python 3.12 or 3.11 is required.
pause
exit /b 1
:venv
".venv\Scripts\python.exe" "%CD%\tools\driver.py" uninstall
set "RESULT=%ERRORLEVEL%"
goto done
:python312
py -3.12 "%CD%\tools\driver.py" uninstall
set "RESULT=%ERRORLEVEL%"
goto done
:python311
py -3.11 "%CD%\tools\driver.py" uninstall
set "RESULT=%ERRORLEVEL%"
goto done
:done
if not "%RESULT%"=="0" if defined FR echo Suppression du pilote interrompue. Consultez le message ci-dessus.
if not "%RESULT%"=="0" if not defined FR echo Virtual camera removal failed or was cancelled. Check the error above.
if "%RESULT%"=="0" if defined FR echo Fin de la suppression du pilote.
if "%RESULT%"=="0" if not defined FR echo Virtual camera removal completed.
pause
exit /b %RESULT%
