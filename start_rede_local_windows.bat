@echo off
cd /d %~dp0
if not exist .venv (
  py -m venv .venv
)
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
set OS_APP_HOST=0.0.0.0
set OS_APP_PORT=5000
python serve.py
pause
