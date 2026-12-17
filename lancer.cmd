@echo off
rem Lance l'API et l'ecran, puis ouvre le navigateur. Double-clic, ou .\lancer.cmd
cd /d "%~dp0"
if not exist env\Scripts\python.exe (
  echo Le dossier env est absent : voir README.md, "Lancer l'application".
  pause
  exit /b 1
)
start "API Ateliers Michel" cmd /k env\Scripts\python -m uvicorn app.main:app --app-dir backend
cd frontend
call npm run dev -- --open
pause
