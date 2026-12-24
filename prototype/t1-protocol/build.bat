@echo off
setlocal
cd /d "%~dp0"
if not exist build mkdir build
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
cl /nologo /c /O2 /Oi- /W4 /WX /GS- /Zl /Fo:build\ T1Protocol.c T1Display.c T1Touch.c
if errorlevel 1 exit /b 1
link /nologo /DLL /NOENTRY /NODEFAULTLIB /SUBSYSTEM:WINDOWS /OUT:build\T1Protocol.dll build\T1Protocol.obj build\T1Display.obj build\T1Touch.obj
exit /b %errorlevel%
