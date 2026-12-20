@echo off
setlocal
cd /d "%~dp0backend"

if not exist ".venv\Scripts\python.exe" (
  echo Creating Python virtual environment...
  py -3 -m venv .venv
  if errorlevel 1 python -m venv .venv
  if errorlevel 1 goto failed
)

".venv\Scripts\python.exe" -c "import fastapi, sqlalchemy, uvicorn, jdatetime" >nul 2>&1
if errorlevel 1 (
  echo Installing backend dependencies...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
)

if not exist "data\store.db" (
  echo Creating the store database and loading demo data...
  ".venv\Scripts\python.exe" -m seed.seed_data
  if errorlevel 1 goto failed
)

echo Backend API: http://127.0.0.1:8001
echo API docs:    http://127.0.0.1:8001/docs
echo Keep this window open while using the store. Press Ctrl+C to stop.
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8001
goto end

:failed
echo Backend startup failed. Check the error above.
:end
pause
