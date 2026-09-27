@echo off
REM Traz do GitHub o painel, o banco e o log da ultima execucao do pipeline
REM (que roda la, as 10h e as 22h: .github/workflows/atualizar.yml).
REM Chamado pelo Agendador de Tarefas uns 45 minutos depois de cada horario.
REM Mesma ideia do atualizar.bat: pasta certa e o que foi dito vai para o log.

REM Mora em windows\: roda a partir da raiz do projeto (a pasta de cima).
cd /d "%~dp0.."
if not exist logs mkdir logs

".venv\Scripts\python.exe" ferramentas\baixar_do_github.py >> logs\log_baixar_do_github.txt 2>&1
echo (%date% %time%, codigo %errorlevel%) >> logs\log_baixar_do_github.txt
