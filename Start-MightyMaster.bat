@echo off
setlocal
title Mighty Master
cd /d "%~dp0App" || exit /b 1
if "%~1"=="" (
    start "Mighty Master" "%~dp0Runtime\python.exe" -I -B launch.py
    exit /b
)
"%~dp0Runtime\python.exe" -I -B launch.py %*
if errorlevel 1 pause
