@echo off
rem Manual MSVC build for the T1 UMDF prototype (no WDK Visual Studio toolset needed).
rem Uses the installed Windows SDK 10.0.28000.0 + WDK 10.1.28000 (tracewpp, UMDF 2.15 headers/stub).
setlocal EnableExtensions
set "ROOT=%~dp0"
set "SRC=%ROOT%DFRDisplayKm"
set "T1=%ROOT%..\t1-protocol"
set "KIT=C:\Program Files (x86)\Windows Kits\10"
set "KITVER=10.0.28000.0"
set "KITBIN=%KIT%\bin\%KITVER%\x64"
set "KITINC=%KIT%\Include\%KITVER%"
set "WPPINC=%KIT%\Include\wdf\umdf\2.15"
set "KITLIB=%KIT%\Lib\%KITVER%\um\x64"
set "WDFLIB=%KIT%\Lib\wdf\umdf\x64\2.15"
set "OBJ=%ROOT%intermediate\DFRDisplayUmdf\x64\Release"
set "OUT=%ROOT%build\DFRDisplayUmdf\x64\Release"
if not exist "%OBJ%" mkdir "%OBJ%"
if not exist "%OUT%" mkdir "%OUT%"

call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1

rem 1. Generate WPP trace templates (.tmh)
"%KITBIN%\tracewpp.exe" -um -scan:"%SRC%\include\Trace.h" -odir:"%OBJ%" -cfgdir:"%KIT%\bin\%KITVER%\WppConfig\Rev1" -gen:{um-default.tpl}*.tmh -DWPP_MACRO_USE_KM_VERSION_FOR_UM=1 -DENABLE_WPP_RECORDER=1 "%SRC%\Device.c" "%SRC%\DfrDisplay.c" "%SRC%\DfrTransport.c" "%SRC%\Driver.c" "%SRC%\Queue.c" "%SRC%\T1UmdfTransport.c"
if errorlevel 1 exit /b 1

rem 2. Compile driver sources and the shared T1 protocol/state-machine sources
set "CFLAGS=/nologo /c /TC /W4 /GS /guard:cf /MD /O2 /D_WIN32_WINNT=0x0A00 /DUMDF_VERSION_MAJOR=2 /DUMDF_VERSION_MINOR=15 /DUMDF_DRIVER /DT1_PROTOCOL_WITH_CRT"
set "INCS=/I"%SRC%\include" /I"%OBJ%" /I"%T1%" /I"%WPPINC%" /I"%KITINC%\shared" /I"%KITINC%\um" /I"%KITINC%\ucrt""

for %%F in (DebugUtils Device DfrDisplay DfrProtocol DfrTransport Driver Queue T1UmdfTransport) do (
    cl %CFLAGS% %INCS% /Fo"%OBJ%\%%F.obj" "%SRC%\%%F.c"
    if errorlevel 1 exit /b 1
)
cl %CFLAGS% %INCS% /Fo"%OBJ%\T1Protocol.obj" "%T1%\T1Protocol.c"
if errorlevel 1 exit /b 1
cl %CFLAGS% %INCS% /Fo"%OBJ%\T1Display.obj" "%T1%\T1Display.c"
if errorlevel 1 exit /b 1

rem 3. Resource
"%KITBIN%\rc.exe" /nologo /I "%SRC%\include" /I "%KITINC%\um" /I "%KITINC%\shared" /fo "%OBJ%\Resource.res" "%SRC%\Resource.rc"
if errorlevel 1 exit /b 1

rem 4. Link UMDF 2.15 DLL (WdfDriverStubUm.lib exports FxDriverEntryUm)
link /nologo /DLL /SUBSYSTEM:WINDOWS,10.0 /MACHINE:X64 /GUARD:CF /DYNAMICBASE /NXCOMPAT ^
    /LIBPATH:"%KITLIB%" /LIBPATH:"%WDFLIB%" /OUT:"%OUT%\DFRDisplayUmdf.dll" ^
    "%OBJ%\DebugUtils.obj" "%OBJ%\Device.obj" "%OBJ%\DfrDisplay.obj" "%OBJ%\DfrProtocol.obj" ^
    "%OBJ%\DfrTransport.obj" "%OBJ%\Driver.obj" "%OBJ%\Queue.obj" "%OBJ%\T1UmdfTransport.obj" ^
    "%OBJ%\T1Protocol.obj" "%OBJ%\T1Display.obj" "%OBJ%\Resource.res" ^
    WdfDriverStubUm.lib wpprecorderum.lib mincore.lib ntdll.lib advapi32.lib
if errorlevel 1 exit /b 1

copy /y "%SRC%\DFRDisplayUmdf.inf" "%OUT%\" >nul
copy /y "%SRC%\DFRUsbCcgp.inf" "%OUT%\" >nul
echo Built: %OUT%\DFRDisplayUmdf.dll
exit /b 0