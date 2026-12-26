@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Creating the local Python environment...
    python -m venv .venv
    if errorlevel 1 goto problem
)
if not exist ".venv\setup-ppt-v2.txt" (
    echo Installing the packages in requirements.txt. Internet access is required once.
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto problem
    echo First install completed > ".venv\setup-ppt-v2.txt"
)
echo Starting ClaimCheck. Leave this window open. Press Ctrl+C to stop.
".venv\Scripts\python.exe" -m streamlit run app.py
if errorlevel 1 goto problem
exit /b 0
:problem
echo Check your Python installation and internet connection. See README.md.
pause
exit /b 1
