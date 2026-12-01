@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
if not exist "%~dp0bootstrap.ps1" (
  echo LOI: Thieu bootstrap.ps1.
  pause
  exit /b 1
)
rem Windows PowerShell must rebuild its own module paths when started from PowerShell 7.
set "PSModulePath="
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -File "%~dp0bootstrap.ps1" -Stop
set "STUDIO_EXIT=%errorlevel%"
if not "%STUDIO_EXIT%"=="0" pause
exit /b %STUDIO_EXIT%
