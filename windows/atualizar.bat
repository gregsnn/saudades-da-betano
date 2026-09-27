@echo off
REM Roda o pipeline sozinho, chamado pelo Agendador de Tarefas do Windows.
REM
REM Duas coisas que uma tarefa agendada nao tem de graca e um terminal tem:
REM
REM   1. Pasta certa. O Agendador pode iniciar de qualquer lugar, e o
REM      projeto le o .env a partir da pasta atual (load_dotenv() sem
REM      caminho) - sem "cd" para a pasta certa, a chave da API nao e
REM      encontrada e a execucao para antes de comecar.
REM   2. Onde foi o print(). Sem terminal ninguem ve o que o pipeline disse
REM      - quantas ligas baixaram, quantas requisicoes sobraram, se alguma
REM      fonte caiu. Tudo isso vai para logs\log_atualizar.txt, com a data de
REM      cada execucao na frente, para dar para saber depois o que rodou
REM      e quando.
REM
REM %~dp0 e a pasta deste arquivo .bat, sempre - funciona mesmo se a pasta
REM do projeto for movida ou copiada para outro lugar.

REM Mora em windows\: roda a partir da raiz do projeto (a pasta de cima).
cd /d "%~dp0.."
if not exist logs mkdir logs

echo. >> logs\log_atualizar.txt
echo ===================================================================== >> logs\log_atualizar.txt
echo %date% %time% >> logs\log_atualizar.txt
echo ===================================================================== >> logs\log_atualizar.txt

".venv\Scripts\python.exe" atualizar.py >> logs\log_atualizar.txt 2>&1

echo. >> logs\log_atualizar.txt
echo (saida %date% %time%, codigo %errorlevel%) >> logs\log_atualizar.txt
