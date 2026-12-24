@echo off
setlocal
set "DIR=%~dp0TouchBarStudio\bin\Release\net10.0-windows10.0.19041.0"
cd /d "%DIR%" || exit /b 1
start "" "%DIR%\TouchBarStudio.exe"