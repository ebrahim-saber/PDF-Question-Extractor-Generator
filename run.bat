@echo off
cd /d "%~dp0"
echo Starting PDF Question Tool...
call venv\Scripts\activate.bat
python src\main.py
