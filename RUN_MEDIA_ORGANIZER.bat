@echo off
REM Media Organizer - Quick Start Batch File
REM Just double-click this file to run!
REM This will organize the D: drive (regardless of where this file is stored)

echo.
echo ======================================================================
echo.
echo MEDIA ORGANIZER - Windows Drive Organization
echo.
echo ======================================================================
echo.
echo IMPORTANT: This script will organize the D: drive
echo (It does NOT matter where this .bat file is stored!)
echo.
echo The following will be SKIPPED:
echo   - D:\GG Wedding
echo   - D:\drive-download-20250909T152310Z-1-001.zip
echo.
echo ======================================================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo.
    echo Please install Python from: https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation
    echo.
    pause
    exit /b 1
)

REM Check if required packages are installed
echo Checking required packages...
pip list | findstr "Pillow opencv-python imagehash exifread openpyxl pdfplumber" >nul
if errorlevel 1 (
    echo Installing required packages...
    echo (This may take 2-5 minutes)
    echo.
    pip install pillow opencv-python imagehash exifread openpyxl pdfplumber
    if errorlevel 1 (
        echo ERROR: Failed to install packages
        pause
        exit /b 1
    )
)

echo.
echo ======================================================================
echo RUNNING MEDIA ORGANIZER (DRY RUN MODE)
echo ======================================================================
echo.
echo This will PREVIEW changes without moving any files
echo Check the output below and review media_organizer.log
echo.
echo ======================================================================
echo.

REM Run the Python script
python media_organizer.py

echo.
echo ======================================================================
echo.
echo Dry run complete! Check the output above and media_organizer.log
echo.
echo Next steps:
echo 1. Review the output and folder structure above
echo 2. Open media_organizer.py in a text editor
echo 3. Find the line: dry_run=True
echo 4. Change it to: dry_run=False
echo 5. Save and run this batch file again
echo.
echo ======================================================================
echo.
pause