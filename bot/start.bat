@echo off
rem Start de AngstDrop-bot op Windows. Maakt bij de eerste keer een eigen Python-omgeving (.venv).
cd /d "%~dp0"
if not exist .venv python -m venv .venv
.venv\Scripts\pip install --quiet --disable-pip-version-check -r requirements.txt
.venv\Scripts\python angstdrop_bot.py
pause
