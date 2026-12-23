@echo off
rem Abre o painel e mantem os jogos atualizados enquanto esta janela ficar aberta.
chcp 65001 >nul
cd /d "%~dp0"
title Futebol Gols

if not exist ".venv\Scripts\python.exe" (
  echo Rode o instalar.bat primeiro.
  pause
  exit /b 1
)
start "" /b cmd /c "timeout /t 6 /nobreak >nul & start http://127.0.0.1:8000"
".venv\Scripts\python.exe" back\central.py
pause
