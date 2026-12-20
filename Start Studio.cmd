@echo off
setlocal
wsl.exe --cd "%~dp0." --exec bash ./start.sh
if errorlevel 1 pause
