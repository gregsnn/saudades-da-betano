@echo off
REM Acompanha os jogos do dia e mantem a aba Ao vivo do painel atualizada.
REM
REM Da para abrir com dois cliques ou chamar pelo Agendador de Tarefas,
REM depois do atualizar.bat. O acompanhar.py dorme sozinho ate perto do
REM primeiro jogo e termina sozinho depois do ultimo - pode ser agendado
REM para de manha, sem se preocupar com o horario dos jogos.
REM
REM Como no atualizar.bat: %~dp0 garante a pasta certa (o .env com a chave
REM da API e lido a partir dela), e o que o monitor diz vai para
REM logs\log_acompanhar.txt, com a data na frente.

REM Mora em windows\: roda a partir da raiz do projeto (a pasta de cima).
cd /d "%~dp0.."
if not exist logs mkdir logs

echo. >> logs\log_acompanhar.txt
echo ===================================================================== >> logs\log_acompanhar.txt
echo %date% %time% >> logs\log_acompanhar.txt
echo ===================================================================== >> logs\log_acompanhar.txt

".venv\Scripts\python.exe" acompanhar.py >> logs\log_acompanhar.txt 2>&1

echo. >> logs\log_acompanhar.txt
echo (saida %date% %time%, codigo %errorlevel%) >> logs\log_acompanhar.txt
