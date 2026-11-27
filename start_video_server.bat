@echo off
cd /d "%~dp0"
echo Starting MATHCLASS-COMPARE local video server...
echo (Keep this window open while using the page)
py -3 -c "import sys" >nul 2>nul
if %errorlevel%==0 (
  py -3 serve_local.py
) else (
  python serve_local.py
)
echo.
echo Server stopped. Press any key to close.
pause >nul
