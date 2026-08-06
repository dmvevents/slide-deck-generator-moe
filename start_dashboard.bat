@echo off
cd /d "%~dp0"
echo Starting Slide Deck Generator...
echo Once it says "Dashboard running", open your browser to http://localhost:5000
echo Leave this window open while your team is using the dashboard.
echo.
python app.py
pause
