@echo off
REM Traz do GitHub o painel, o banco e o log da ultima execucao do pipeline
REM (que roda la, as 10h e as 22h: .github/workflows/atualizar.yml).
REM Chamado pelo Agendador de Tarefas uns 45 minutos depois de cada horario.
REM Mesma ideia do atualizar.bat: pasta certa e o que foi dito vai para o log.

cd /d "%~dp0"

".venv\Scripts\python.exe" ferramentas\baixar_do_github.py >> log_baixar_do_github.txt 2>&1
echo (%date% %time%, codigo %errorlevel%) >> log_baixar_do_github.txt
