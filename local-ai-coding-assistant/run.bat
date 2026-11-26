@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv || goto :error
call .venv\Scripts\activate.bat || goto :error
python -m pip install -r requirements.txt || goto :error
python -m streamlit run app.py
goto :eof
:error
echo Setup failed. Check that Python is installed and added to PATH.
pause
