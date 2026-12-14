
@echo off
cd /d "%~dp0"

".venv\Scripts\python.exe" "tum_bina_3d.py"

if errorlevel 1 pause
