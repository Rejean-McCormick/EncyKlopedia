@echo off
setlocal
cd /d "%~dp0"
title EncyKlopedia V9 - Station
set "DB=C:\EncyKlopedia_Registry_V9_NATIVE\mesh.sqlite"
if not exist "%~dp0ENCYK_V9.py" (
    echo ERREUR : ENCYK_V9.py absent du dossier du lanceur.
    pause
    exit /b 1
)
if not exist "%DB%" (
    echo ERREUR : registre V9 introuvable. Aucune initialisation automatique.
    pause
    exit /b 1
)
py -3 -u "%~dp0ENCYK_V9.py" --db "%DB%" serve
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
    echo Echec du demarrage ou moteur deja actif. Code : %RC%
    pause
)
exit /b %RC%
