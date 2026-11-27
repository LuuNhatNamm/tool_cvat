@echo off
setlocal
cd /d "%~dp0"
python -m web.run_hackathon_bridge
if errorlevel 1 pause
