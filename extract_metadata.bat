@echo off
REM ============================================================
REM Blender Metadata Extraction Script
REM Extracts 3D metadata (vertices, dimensions, materials, etc.)
REM from all assets in the catalog using Blender
REM ============================================================

cd /d "%~dp0"

echo.
echo ============================================================
echo   BLENDER METADATA EXTRACTION
echo ============================================================
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    pause
    exit /b 1
)

REM Default batch size
set BATCH_SIZE=50
set TIMEOUT=120

REM Parse command line arguments
if "%1"=="" goto :run
if "%1"=="all" (
    set BATCH_SIZE=0
    echo Mode: Extract ALL remaining assets
) else if "%1"=="quick" (
    set BATCH_SIZE=20
    set TIMEOUT=60
    echo Mode: Quick batch (20 files, 60s timeout)
) else if "%1"=="full" (
    set BATCH_SIZE=0
    set TIMEOUT=180
    echo Mode: Full extraction (all files, 3min timeout)
) else (
    set BATCH_SIZE=%1
    echo Mode: Custom batch size (%1 files)
)

:run
echo.
echo Batch size: %BATCH_SIZE% (0 = all remaining)
echo Timeout per file: %TIMEOUT% seconds
echo.
echo Starting extraction...
echo.

python run_metadata_batch.py -n %BATCH_SIZE% -t %TIMEOUT%

echo.
echo ============================================================
echo   EXTRACTION COMPLETE
echo ============================================================
echo.
echo To view results, run: python run_server.py
echo Then open: http://127.0.0.1:5000
echo.

pause



