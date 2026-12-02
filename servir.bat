@echo off
rem Abre o mapa local em http://localhost:8000 (servidor com suporte a HTTP Range).
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" site\servir.py 8000 --abrir
) else (
  python site\servir.py 8000 --abrir
)
