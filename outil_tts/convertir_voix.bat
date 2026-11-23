@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo Conversion des enregistrements de D:\SousTitresSTANLEY\Mes_enregistrements vers la voix du narrateur...
"cosyvoice\.venv\Scripts\python.exe" convertir_voix.py %* 2> "conversion_erreurs.log"
echo.
echo Resultats : D:\SousTitresSTANLEY\Test_Voix\Conversion
pause
