@echo off
rem Double-click to start VoiceSageAI: starts the API + dashboard and opens it in your browser.
rem   start_voicesageai.bat            uses port 8000
rem   start_voicesageai.bat 8010       uses another port
rem Close the black "VoiceSageAI server" window to stop it. If it is already running, this only opens the browser.
setlocal
set "PORT=%~1"
if "%PORT%"=="" set "PORT=8000"
set "URL=http://127.0.0.1:%PORT%"
cd /d "%~dp0"

if not exist ".venv\Scripts\activate.bat" (
  echo Could not find .venv. Create it first:  python -m venv .venv  then  .venv\Scripts\activate  and  pip install -r requirements.txt
  pause & exit /b 1
)
if not exist "data\current.json" (
  echo There is no published data yet. Build it first:  scripts\refresh_data.bat
  pause & exit /b 1
)

rem Already running? Just open the browser.
powershell -NoProfile -Command "try { if ((Invoke-WebRequest -UseBasicParsing '%URL%/api/v1/health' -TimeoutSec 2).StatusCode -eq 200) { exit 0 } } catch {}; exit 1"
if %ERRORLEVEL%==0 (
  echo VoiceSageAI is already running at %URL%
  start "" "%URL%"
  exit /b 0
)

echo Starting VoiceSageAI on %URL% ...
start "VoiceSageAI server" cmd /k "call .venv\Scripts\activate.bat && python -m voicesageai.api --db data\current.json --port %PORT%"

rem Wait up to 90 seconds for the server to answer, then open the browser.
powershell -NoProfile -Command "for ($i = 0; $i -lt 90; $i++) { try { if ((Invoke-WebRequest -UseBasicParsing '%URL%/api/v1/health' -TimeoutSec 2).StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Seconds 1 }; exit 1"
if %ERRORLEVEL%==0 (
  start "" "%URL%"
) else (
  echo The server did not answer in 90 seconds. Look at the "VoiceSageAI server" window for the error.
  pause
)
exit /b 0
