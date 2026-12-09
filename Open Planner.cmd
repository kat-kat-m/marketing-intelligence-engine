@echo off
rem Starts the Marketing Intelligence Engine. First run creates the Python environment.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Setting up for the first time...
  python -m venv .venv || (echo Python 3.11+ is required: https://www.python.org/downloads/ & pause & exit /b 1)
)
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
".venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless false --browser.gatherUsageStats false
pause
