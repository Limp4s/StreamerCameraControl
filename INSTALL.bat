@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "FR="
findstr /i /r /c:"language.*fr" "%~dp0config.json" >nul 2>nul && set "FR=1"
if /i "%~1"=="/uninstall" "%~dp0UNINSTALL.bat"
pushd "%~dp0" || goto badfolder
if not exist "tools\install.py" goto incomplete
if not exist "src\__init__.py" goto incomplete
set "APP_VERSION="
for /f "tokens=3" %%V in ('findstr /b "__version__" src\__init__.py') do set "APP_VERSION=%%~V"
if not defined APP_VERSION goto incomplete
title Streamer Camera Control %APP_VERSION%
echo.
echo    Streamer Camera Control %APP_VERSION%
if defined FR echo    Installation  /  Windows x64
if not defined FR echo    Camera setup  /  Windows x64
echo.
set "PYTHONUTF8=1"
set "PYTHONHOME="
set "PYTHONPATH="
set "TRIED="
set "CHECK=import platform,struct,sys;sys.exit(not (sys.implementation.name=='cpython' and sys.version_info[:2] in ((3,11),(3,12)) and struct.calcsize('P')==8 and platform.machine().lower() in ('amd64','x86_64')))"
:find
py -3.12 -c "%CHECK%" >nul 2>&1 && goto python312
py -3.11 -c "%CHECK%" >nul 2>&1 && goto python311
for %%V in (312 311) do (
    if exist "%LocalAppData%\Programs\Python\Python%%V\python.exe" (
        "%LocalAppData%\Programs\Python\Python%%V\python.exe" -c "%CHECK%" >nul 2>&1 && (
            set "EXE=%LocalAppData%\Programs\Python\Python%%V\python.exe"
            goto direct
        )
    )
)
python -c "%CHECK%" >nul 2>&1 && goto onpath
if defined TRIED goto missing
where winget >nul 2>&1 || goto missing
if defined FR echo Python 3.12 ou 3.11 x64 introuvable.
if not defined FR echo Python 3.12 or 3.11 x64 not found.
if defined FR echo Installation de Python 3.12 x64 pour cet utilisateur...
if not defined FR echo Installing Python 3.12 x64 for the current user...
set "TRIED=1"
winget install --id Python.Python.3.12 --exact --scope user --silent --disable-interactivity --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto missing
goto find
:onpath
set "EXE=python"
:direct
"%EXE%" "tools\install.py"
set "RESULT=%ERRORLEVEL%"
goto done
:badfolder
if defined FR echo Impossible d'ouvrir le dossier. Extrayez le ZIP dans un dossier local accessible en lecture et en modification.
if not defined FR echo Cannot open the setup folder. Extract the ZIP to a writable local folder.
pause
exit /b 1
:incomplete
if defined FR echo Fichiers d'installation manquants. Extrayez tout le contenu du ZIP avant de relancer INSTALL.bat.
if not defined FR echo Missing installer or version metadata. Extract the entire ZIP before running setup.
popd
pause
exit /b 1
:python312
py -3.12 "tools\install.py"
set "RESULT=%ERRORLEVEL%"
goto done
:python311
py -3.11 "tools\install.py"
set "RESULT=%ERRORLEVEL%"
goto done
:missing
popd
if defined FR echo Installez Python 3.12 x64 depuis python.org, puis relancez INSTALL.bat.
if not defined FR echo Install Python 3.12 x64 from python.org, then reopen INSTALL.bat.
pause
exit /b 1
:done
popd
if not "%RESULT%"=="0" if defined FR echo Streamer Camera Control - erreur d'installation ^(code %RESULT%^).
if not "%RESULT%"=="0" if not defined FR echo Streamer Camera Control - installation failed ^(code %RESULT%^).
pause
exit /b %RESULT%
