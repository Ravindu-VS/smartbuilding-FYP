@echo off
rem Double-click to run the guided Room 101 demo from this PC (needs Python and the same Wi-Fi as the Pi).
cd /d "%~dp0.."
if exist ".venv\Scripts\python.exe" (set PY=.venv\Scripts\python.exe) else (set PY=python)
%PY% scripts\demo_room101.py %*
pause
