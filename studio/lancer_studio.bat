@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo Studio doublage : http://localhost:8765  (fermer cette fenetre pour arreter)
start "" http://localhost:8765
"..\outil_tts\cosyvoice\.venv\Scripts\python.exe" serveur.py
pause
