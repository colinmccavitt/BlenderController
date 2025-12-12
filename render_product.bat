@echo off
REM ============================================================
REM Product Brochure Renderer
REM Creates professional multi-angle renders of a 3D model
REM ============================================================

setlocal enabledelayedexpansion

cd /d "%~dp0"

set BLENDER_PATH="C:\Program Files\Blender Foundation\Blender 5.0\blender.exe"
set SCRIPT_PATH=%~dp0scripts\product_renders.py

REM Check arguments
if "%~1"=="" (
    echo.
    echo Usage: render_product.bat "path\to\model" [output_folder]
    echo.
    echo Examples:
    echo   render_product.bat "C:\Models\helicopter.blend"
    echo   render_product.bat "C:\Models\helicopter.fbx" "C:\Renders\helicopter"
    echo.
    echo Supported formats: .blend, .fbx, .obj, .gltf, .glb, .stl, .dae
    echo.
    pause
    exit /b 1
)

set MODEL_PATH=%~1
set MODEL_NAME=%~n1

REM Default output directory
if "%~2"=="" (
    set OUTPUT_DIR=%~dp0renders\%MODEL_NAME%
) else (
    set OUTPUT_DIR=%~2
)

echo.
echo ============================================================
echo   PRODUCT BROCHURE RENDERER
echo ============================================================
echo.
echo Model:  %MODEL_PATH%
echo Output: %OUTPUT_DIR%
echo.
echo This will render 11 professional camera angles:
echo   - Hero shots (front 3/4, rear 3/4)
echo   - Side views (left, right)
echo   - Front and rear
echo   - Top view
echo   - Dramatic angles (low, high)
echo   - Detail shots (cockpit, tail)
echo.
echo Estimated time: 5-15 minutes (depending on GPU)
echo.
echo Press any key to start rendering...
pause >nul

echo.
echo Starting Blender...
echo.

%BLENDER_PATH% --background --python "%SCRIPT_PATH%" -- "%MODEL_PATH%" "%OUTPUT_DIR%"

echo.
echo ============================================================
echo   DONE!
echo ============================================================
echo.
echo Renders saved to: %OUTPUT_DIR%
echo.

REM Open output folder
explorer "%OUTPUT_DIR%"

pause



