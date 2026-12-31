@echo off
cd /d "%~dp0"
if exist .venv\ready goto run
echo First start: installing. Keep the internet on and wait a few minutes...
py -m venv .venv || python -m venv .venv || goto nopython
.venv\Scripts\python -m pip install -r requirements.txt || goto fail
echo ok> .venv\ready
:run
start "" /min cmd /c "timeout /t 5 >nul & start http://localhost:5000"
echo Keep this window open while using the website.
.venv\Scripts\python app.py
pause
exit /b
:nopython
echo Python is missing. Install it, tick "Add python.exe to PATH", then run start.bat again.
start https://www.python.org/downloads/
pause
exit /b
:fail
echo Installation failed. Check the internet connection and run start.bat again.
pause
