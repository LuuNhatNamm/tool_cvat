@echo off
setlocal
cd /d "%~dp0"
echo Traffic Label Web: http://127.0.0.1:8765
python -m uvicorn web.server:app --host 127.0.0.1 --port 8765
if errorlevel 1 pause
