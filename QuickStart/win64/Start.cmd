@echo off
setlocal
if not "%~1"=="" goto explicit
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0package\start.ps1" -Action Local
goto done
:explicit
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0package\start.ps1" %*
:done
set "rc=%errorlevel%"
if not "%rc%"=="0" pause
exit /b %rc%
