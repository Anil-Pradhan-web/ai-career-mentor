@echo off
echo.
echo  =========================================
echo   AI Career Mentor - Starting Servers...
echo  =========================================
echo.

:: Detect Python executable (backend venv -> root venv -> system python)
set "PY_CMD=python"
if exist "%~dp0backend\venv\Scripts\python.exe" (
    set "PY_CMD=%~dp0backend\venv\Scripts\python.exe"
) else if exist "%~dp0venv\Scripts\python.exe" (
    set "PY_CMD=%~dp0venv\Scripts\python.exe"
)

echo  [1/2] Starting Backend (FastAPI - Port 8000)...
start "Backend - FastAPI" cmd /k "cd /d %~dp0backend && set PYTHONPATH=.&& %PY_CMD% -m uvicorn app.main:app --reload --port 8000"

timeout /t 2 /nobreak >nul

echo  [2/2] Starting Frontend (Vite SPA - Port 3000)...
start "Frontend - Vite SPA" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo  =========================================
echo   Both servers started!
echo   Backend  -> http://localhost:8000
echo   Frontend -> http://localhost:3000
echo   API Docs -> http://localhost:8000/docs
echo  =========================================
echo.
pause
