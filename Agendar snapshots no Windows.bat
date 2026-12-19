@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Isto cria uma tarefa no Agendador do Windows que tira snapshots
echo a cada 6 horas, mesmo com o Radar fechado (o computador precisa estar ligado).
echo O Radar respeita o intervalo escolhido em Meu Radar (6, 12 ou 24 h).
echo.
set /p OK=Quer criar a tarefa? (S/N): 
if /i not "%OK%"=="S" goto fim
schtasks /create /f /sc HOURLY /mo 6 /tn "Radar Viral Global - Snapshots" /tr "\"%~dp0Snapshot Agendado.bat\""
echo.
echo Pronto. Para remover depois: schtasks /delete /tn "Radar Viral Global - Snapshots" /f
:fim
pause
