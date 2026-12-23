@echo off
rem Prepara o painel nesta maquina. Rode uma vez, e de novo quando o codigo mudar.
chcp 65001 >nul
cd /d "%~dp0"

where git >nul 2>nul || (echo Falta o Git: https://git-scm.com/download/win & goto erro)
where npm >nul 2>nul || (echo Falta o Node.js 24 ou mais novo: https://nodejs.org & goto erro)

if not exist ".venv\Scripts\python.exe" (
  py -3.13 -m venv .venv 2>nul || python -m venv .venv || (echo Falta o Python 3.13: https://www.python.org/downloads & goto erro)
)
echo Bibliotecas do Python...
".venv\Scripts\python.exe" -m pip install -q -r back\requirements.txt -r back\requirements-servidor.txt || goto erro

echo Tela...
pushd front
call npm ci --no-audit --no-fund || (popd & goto erro)
call npm run build || (popd & goto erro)
popd

".venv\Scripts\python.exe" back\ferramentas\trazer_historico.py || goto erro

if not exist ".env" (
  echo FOOTBALL_DATA_API_KEY=> .env
)
findstr /b "BSD_API_KEY=" .env >nul || (
  echo.>> .env
  echo BSD_API_KEY=>> .env
  echo.
  echo Abri o arquivo .env: cole cada chave depois do = da linha dela e salve.
  echo FOOTBALL_DATA_API_KEY e a da football-data.org; BSD_API_KEY, a da sports.bzzoiro.com.
  notepad .env
)
echo.
echo Pronto. Abra o painel com o iniciar.bat.
pause
exit /b 0

:erro
echo.
echo Parou aqui. A mensagem acima diz o motivo.
pause
exit /b 1
