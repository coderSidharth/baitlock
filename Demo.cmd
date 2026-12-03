@echo off
setlocal
cd /d "%~dp0"
where uv.exe >nul 2>&1 || goto :setup
where npm.cmd >nul 2>&1 || goto :setup
set "PYTHONUTF8=1"
uv run --frozen --project server --python 3.12 scripts/windows_demo.py %*
if not errorlevel 1 exit /b 0
goto :failed

:setup
echo Install the missing tools from Windows Terminal, then double-click Demo.cmd again.
echo   winget install --id OpenJS.NodeJS.22 -e
echo   winget install --id astral-sh.uv -e
:failed
if /i not "%~1"=="--check" pause
exit /b 1
