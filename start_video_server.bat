@echo off
cd /d "%~dp0"
echo Starting MATHCLASS-COMPARE local video server...
where python >nul 2>nul
if %errorlevel%==0 (
  python serve_local.py
) else (
  py -3 serve_local.py
)
echo.
echo Server stopped. Press any key to close.
pause >nul
