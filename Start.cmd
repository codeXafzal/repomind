@echo off
setlocal
cd /d "%~dp0backend"
where npm.cmd >nul 2>nul || goto fail
where ollama >nul 2>nul || goto fail
ollama list || goto fail
if not exist .venv\Scripts\python.exe (
  py -3.11 -m venv .venv || py -3.12 -m venv .venv || goto fail
)
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
cd /d "%~dp0frontend"
call npm.cmd ci || goto fail
start "RepoMind Web" cmd /k "npm.cmd run dev"
cd /d "%~dp0backend"
echo Open http://127.0.0.1:3000 once both servers are ready.
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
exit /b
:fail
echo Check the error above. See README.md for manual setup.
pause
exit /b 1
