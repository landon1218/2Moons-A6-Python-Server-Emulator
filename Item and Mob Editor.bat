@echo off
setlocal
title 2Moons Item, Mob Drop ^& Itemset Editor

rem Everything is relative to this .bat, so the folder can live anywhere on any PC.
set "ROOT=%~dp0"

if not exist "%ROOT%editor\drop_editor.py" (
    echo.
    echo   editor\drop_editor.py was not found next to this file. Keep this .bat in the server's root folder.
    echo.
    pause
    exit /b 1
)

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
    echo.
    echo   Python 3 was not found. Install it from https://www.python.org/downloads/
    echo   ^(tick "Add python.exe to PATH"^) and run this file again.
    echo.
    pause
    exit /b 1
)

rem Pillow decodes textures for the 3D previews; the table editing works without it.
%PY% -c "import PIL" >nul 2>nul || (
    echo Installing Pillow for the 3D preview textures...
    %PY% -m pip install --user pillow
)

cd /d "%ROOT%"
%PY% -u editor\drop_editor.py %*
echo.
pause
