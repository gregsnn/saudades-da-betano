@echo off
REM Abre o servidor do painel: http://localhost:8000 neste PC, e no celular
REM (mesmo wifi) pelo IP deste PC, porta 8000. Na primeira vez o Windows
REM pergunta se libera a porta no firewall: "Redes privadas" basta.
REM Fechar esta janela desliga o servidor.
REM
REM A tela (painel/, React + TypeScript) precisa estar compilada em
REM painel\dist: se nao estiver, compila antes (precisa do Node instalado).

REM Mora em windows\: roda a partir da raiz do projeto (a pasta de cima).
cd /d "%~dp0.."
if not exist "painel\dist\index.html" (
  echo Compilando a tela...
  pushd painel
  call npm ci
  call npm run build
  popd
)
".venv\Scripts\python.exe" -m uvicorn servidor.app:app --host 0.0.0.0 --port 8000
