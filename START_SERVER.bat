@echo off
REM WineGlasses Server Startup Script for Windows

REM Ensure we run from the directory containing this script
cd /d "%~dp0"

echo Starting WineGlasses Server...
echo.

REM Check if virtual environment exists
if not exist ".venv\" (
    echo Virtual environment not found. Creating one...
    python -m venv .venv
    echo.
)

REM Activate virtual environment
echo Activating virtual environment...
call .venv\Scripts\activate.bat

REM Check if dependencies are installed
echo Checking dependencies...
pip show streamlit >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    pip install -r requirements.txt
    echo.
)

REM Start the server
echo Starting Streamlit server...
echo.
echo Server will be available at: http://localhost:8501
echo.
echo Press Ctrl+C to stop the server
echo.

python -m streamlit run app/main.py --server.port 8501

pause



