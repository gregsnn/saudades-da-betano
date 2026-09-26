@echo off
REM Abre o servidor do painel: http://localhost:8000 neste PC, e no celular
REM (mesmo wifi) pelo IP deste PC, porta 8000. Na primeira vez o Windows
REM pergunta se libera a porta no firewall: "Redes privadas" basta.
REM Fechar esta janela desliga o servidor.

cd /d "%~dp0"
".venv\Scripts\python.exe" -m uvicorn servidor.app:app --host 0.0.0.0 --port 8000
