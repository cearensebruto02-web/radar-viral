@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Instalar Radar Viral
set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "import sys" >nul 2>nul && set "PY=python"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if defined PY goto instalar
echo O Python nao foi encontrado. Ele e gratis e necessario.
set /p OK=Instalar o Python agora? (S/N): 
if /i not "%OK%"=="S" goto fim
winget install -e --id Python.Python.3.12 --source winget
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY (
  echo Feche esta janela e abra o Instalar.bat de novo.
  goto fim
)
:instalar
%PY% instalar.py --guiado
:fim
echo.
pause
