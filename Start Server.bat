@echo off
setlocal
title 2Moons A6 Server (127.0.0.1)

rem Everything is relative to this .bat, so the folder can live anywhere on any PC.
set "ROOT=%~dp0"
set "SERVER=%ROOT%server"

if not exist "%SERVER%\run_server.py" (
    echo.
    echo   server\run_server.py was not found next to this file:
    echo     %SERVER%
    echo   Keep "Start Server.bat" in the server's root folder, beside the "server" folder.
    echo.
    pause
    exit /b 1
)

rem Game data: share\ and script\ in the root folder (data\share + data\script also accepted).
set "DATAOK="
if exist "%ROOT%share\" if exist "%ROOT%script\" set "DATAOK=1"
if exist "%ROOT%data\share\" if exist "%ROOT%data\script\" set "DATAOK=1"
if not defined DATAOK (
    echo.
    echo   The game data folders "share" and "script" were not found.
    echo   Copy them from the client's data folder into the server's root directory:
    echo.
    echo     %ROOT%share
    echo     %ROOT%script
    echo.
    echo   then run this file again.
    echo.
    pause
    exit /b 1
)

rem Python 3: prefer the "py" launcher, fall back to python on PATH.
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

cd /d "%SERVER%"
echo Starting 2Moons server from %SERVER%
echo Login 127.0.0.1:17880  Game 127.0.0.1:15005  Control panel http://127.0.0.1:8080
echo.
%PY% -u run_server.py
echo.
echo Server stopped.
pause
