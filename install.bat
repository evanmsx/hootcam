@echo off
setlocal
cd /d "%~dp0"

if not exist requirements.txt (
    echo Error: requirements.txt is missing.
    exit /b 1
)

:: Create a virtual environment
python -m venv venv
if errorlevel 1 (
    echo Error: could not create the virtual environment.
    echo Install Python 3.9 to 3.12 from https://www.python.org/downloads/ and try again.
    exit /b 1
)

:: Activate the virtual environment
call venv\Scripts\activate.bat

:: Upgrade pip
python -m pip install --upgrade pip

:: Install dependencies
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo Error: dependency installation failed. Check your internet connection.
    exit /b 1
)

echo.
echo Installation complete. Start the app with run.bat
