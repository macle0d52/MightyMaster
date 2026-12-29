@echo off
setlocal
title Mighty Master
cd /d "%~dp0App" || exit /b 1
"%~dp0Runtime\python.exe" -I -B launch.py %*
if errorlevel 1 pause
