@echo off
setlocal
cd /d "%~dp0"

if not exist venv\Scripts\activate.bat (
    echo Error: venv is missing. Run install.bat first.
    exit /b 1
)

:: Activate the virtual environment
call venv\Scripts\activate.bat

:: Run the Flask app
python app.py
