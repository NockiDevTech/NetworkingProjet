@echo off
REM ============================================================
REM  IP Architect - construction de l'executable Windows (Phase 6)
REM  A lancer sous Windows, dans le dossier du projet :
REM      build_windows.bat
REM  Resultat : dist\IPArchitect\IPArchitect.exe (dossier autonome)
REM  PyInstaller ne fait pas de cross-compilation : le .exe se
REM  construit sur Windows, depuis les sources du projet.
REM ============================================================
setlocal
cd /d %~dp0

if not exist .venv (
    echo Creation de l'environnement virtuel...
    python -m venv .venv
)
call .venv\Scripts\activate.bat

python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
pyinstaller IPArchitect.spec --noconfirm

echo.
echo ============================================================
echo  Termine : dist\IPArchitect\IPArchitect.exe
echo  Distribuez tout le dossier dist\IPArchitect (exe + _internal).
echo  La base de donnees sera creee dans dist\IPArchitect\data
echo  au premier lancement.
echo ============================================================
pause
