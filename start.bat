@echo off
title Warehouse Manager
cd /d "%~dp0"

py -3.11 --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3.11 not found.
    echo Install it from https://www.python.org/downloads/
    pause
    exit /b 1
)

py -3.11 main.py

if errorlevel 1 (
    echo.
    echo [ERROR] Application exited with an error.
    pause
)
