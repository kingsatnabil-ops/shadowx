@echo off
rem ShadowX - installeur local facile (Windows)
rem Idempotent, aucune installation globale : Pillow (seule dependance
rem requise) va dans un venv local .venv\ si elle n'est pas deja la.
rem python et ffmpeg doivent deja etre installes (on ne les installe pas).
rem Usage : install.bat [--check]
setlocal
cd /d "%~dp0"
set MODE=install
if "%~1"=="--check" set MODE=check
if "%~1"=="--dry-run" set MODE=check

echo === ShadowX - installation locale ===
if "%MODE%"=="check" echo (mode verification : rien ne sera ecrit ni installe)
echo.
set MANQUE=0

where python >nul 2>nul
if errorlevel 1 (
  echo [MANQUE] python introuvable.
  echo          Installe Python 3 depuis https://www.python.org/downloads/
  echo          ^(coche "Add python.exe to PATH"^), puis relance ce script.
  set MANQUE=1
) else (
  for /f "delims=" %%v in ('python --version 2^>^&1') do echo [OK]     %%v
)

where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo [MANQUE] ffmpeg introuvable ^(requis pour les videos^).
  echo          winget install Gyan.FFmpeg  puis relance ce script.
  set MANQUE=1
) else (
  echo [OK]     ffmpeg present
)
where ffprobe >nul 2>nul
if errorlevel 1 (
  echo [MANQUE] ffprobe introuvable ^(fourni avec ffmpeg^).
  set MANQUE=1
) else (
  echo [OK]     ffprobe present
)

set PYAUTILISER=
python -c "import PIL" >nul 2>nul
if not errorlevel 1 (
  set PYAUTILISER=python
  echo [OK]     Pillow deja installe - rien a installer.
) else if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import PIL" >nul 2>nul
  if not errorlevel 1 (
    set PYAUTILISER=.venv\Scripts\python.exe
    echo [OK]     Pillow present dans .venv\ - rien a installer.
  )
)

if "%PYAUTILISER%"=="" (
  if "%MODE%"=="check" (
    echo [MANQUE] Pillow absent : install.bat creera un venv local .venv\
    echo          et y installera Pillow. Rien en global.
    set MANQUE=1
  ) else (
    if not exist ".venv\Scripts\python.exe" (
      echo [..]     Creation de l'environnement local .venv\ ...
      python -m venv .venv
      if errorlevel 1 (
        echo [ERREUR] Creation du venv impossible.
        exit /b 1
      )
    )
    echo [..]     Installation de Pillow dans .venv\ ...
    ".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip Pillow
    ".venv\Scripts\python.exe" -c "import PIL" >nul 2>nul
    if errorlevel 1 (
      echo [ERREUR] Installation de Pillow echouee ^(reseau ?^). Reessaie.
      exit /b 1
    )
    set PYAUTILISER=.venv\Scripts\python.exe
    echo [OK]     Pillow installe dans .venv\
  )
)

echo.
if "%MANQUE%"=="1" (
  echo === Il manque encore quelque chose ^(voir ci-dessus^). ===
  echo Corrige le point [MANQUE], puis relance : install.bat
  exit /b 1
)
echo === ShadowX est pret. Prochaines etapes ^(2 minutes^) ===
echo   1. Voir le catalogue :   %PYAUTILISER% shadowx.py list
echo   2. Chercher un clip :    %PYAUTILISER% shadowx.py search "bijou tennis"
echo   3. Voir les compteurs :  %PYAUTILISER% shadowx.py stats
echo Guide complet pour testeurs : README-TESTEURS.md
exit /b 0
