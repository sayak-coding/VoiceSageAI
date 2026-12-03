@echo off
rem Brings the VoiceSageAI data up to now (new feedback, cleaning, text analysis, priorities, alerts) and publishes it.
rem Run it by hand, or let Windows Task Scheduler run it every day (scripts\schedule_refresh.ps1 sets that up).
rem   refresh_data.bat            uses the SQLite warehouse (works everywhere)
rem   refresh_data.bat duckdb     uses DuckDB instead
rem Everything it prints goes to data\refresh_task.log. The dashboard keeps running and switches to the new data by itself.
setlocal
set "ENGINE=%~1"
if "%ENGINE%"=="" set "ENGINE=sqlite"
cd /d "%~dp0.."
if exist ".venv\Scripts\activate.bat" call ".venv\Scripts\activate.bat"
if not exist data mkdir data
echo [%date% %time%] refresh started (engine %ENGINE%) >> data\refresh_task.log
python -m voicesageai.ops.refresh --data data --engine %ENGINE% >> data\refresh_task.log 2>&1
set "CODE=%ERRORLEVEL%"
echo [%date% %time%] refresh finished with code %CODE% >> data\refresh_task.log
exit /b %CODE%
