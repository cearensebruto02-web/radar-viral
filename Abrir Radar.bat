@echo off
chcp 65001 >nul
cd /d "%~dp0"
title RADAR VIRAL
set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY (
  echo Rode o Instalar.bat primeiro.
  pause
  exit /b 1
)
if not exist ".env" copy ".env.example" ".env" >nul
%PY% server.py --fundo
if errorlevel 1 pause
