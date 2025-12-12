@echo off
REM ============================================================
REM Start Asset Catalog Web Server
REM ============================================================

cd /d "%~dp0"

echo.
echo ============================================================
echo   ASSET CATALOG WEB SERVER
echo ============================================================
echo.
echo Starting server at http://127.0.0.1:5000
echo Press Ctrl+C to stop
echo.

python run_server.py



