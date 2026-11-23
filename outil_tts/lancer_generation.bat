@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo Generation des voix FR - on peut fermer et relancer, ca reprend ou ca s'est arrete.
".venv\Scripts\python.exe" generer_voix.py %* 2> "generation_erreurs.log"
echo.
echo Termine. Journal : D:\SousTitresSTANLEY\Voix_FR\journal.csv
pause
