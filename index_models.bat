@echo off
REM ============================================================
REM Index 3D Models
REM Scans the models directory and builds the searchable catalog
REM ============================================================

cd /d "%~dp0"

echo.
echo ============================================================
echo   3D MODEL INDEXER
echo ============================================================
echo.

python run_indexer.py %*

echo.
echo ============================================================
echo   INDEXING COMPLETE
echo ============================================================
echo.
echo Next steps:
echo   1. Run extract_metadata.bat to get Blender metadata
echo   2. Run start_server.bat to view the catalog
echo.

pause



