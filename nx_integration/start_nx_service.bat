@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

set "RUN_JOURNAL="
set "found_count=0"

echo ================================================
echo          NX Service Launcher
echo ================================================
echo.

:: Priority 1: Check environment variable UGII_BASE_DIR
echo [Priority 1] Checking environment variable UGII_BASE_DIR...
if defined UGII_BASE_DIR (
    set "INSTALLDIR=!UGII_BASE_DIR!"
    if "!INSTALLDIR:~-1!"=="\" set "INSTALLDIR=!INSTALLDIR:~0,-1!"
    set "RUN_JOURNAL=!INSTALLDIR!\NXBIN\run_journal.exe"
    echo   UGII_BASE_DIR = !INSTALLDIR!
    echo   run_journal.exe = !RUN_JOURNAL!
    if exist "!RUN_JOURNAL!" (
        echo   [OK] Path exists
    ) else (
        echo   [FAIL] Path not found
        set "RUN_JOURNAL="
    )
) else (
    echo   UGII_BASE_DIR not set
)

:: Priority 2: Search registry for all NX installations
echo.
echo [Priority 2] Searching registry for NX installations...

:: Search first path
call :search_nx "HKLM\SOFTWARE\Siemens"

:: Search second path
call :search_nx "HKLM\SOFTWARE\WOW6432Node\Siemens"

if !found_count! equ 0 (
    echo   No NX installations found
)

:: Priority 3: Check default path
echo.
echo [Priority 3] Checking default path...
set "default_path=F:\RUANJIAN\Siemens\NX2306\NXBIN\run_journal.exe"
echo   Default path: !default_path!
if exist "!default_path!" (
    echo   [OK] Default path exists
    if not defined RUN_JOURNAL (
        set "RUN_JOURNAL=!default_path!"
        echo   Selected as fallback
    )
) else (
    echo   [FAIL] Default path not found
)

:: Final check and launch
echo.
echo ================================================
if defined RUN_JOURNAL (
    echo Selected NX path:
    echo   !RUN_JOURNAL!
    echo.
    echo Starting NX service...
    echo ================================================
    echo.
    "%RUN_JOURNAL%" "%~dp0nx_service.py"
) else (
    echo ERROR: Cannot find valid NX installation!
    echo.
    echo Please try:
    echo 1. Set environment variable UGII_BASE_DIR
    echo 2. Ensure NX is properly installed
    echo 3. Check registry for NX entries
    echo.
    pause
    exit /b 1
)

pause
exit /b 0

:: Subroutine: Search for NX installations in registry
:search_nx
set "base_path=%~1"
echo   Searching: %base_path%

reg query "%base_path%" >nul 2>&1
if errorlevel 1 (
    echo   Path not found, skipping
    echo.
    exit /b
)

for /f "tokens=*" %%k in ('reg query "%base_path%" 2^>nul ^| findstr /i /c:"NX "') do (
    set "nx_key=%%k"
    set "nx_key=!nx_key:"=!"
    for /f "tokens=*" %%x in ("!nx_key!") do set "nx_key=%%x"
    
    echo.
    echo   Found: !nx_key!
    
    :: Try to read INSTALLDIR value
    set "install_dir="
    for /f "tokens=2*" %%a in ('reg query "!nx_key!" /v INSTALLDIR 2^>nul ^| findstr INSTALLDIR') do (
        set "install_dir=%%b"
    )
    
    :: Also try UGII_BASE_DIR if INSTALLDIR not found
    if not defined install_dir (
        for /f "tokens=2*" %%a in ('reg query "!nx_key!" /v UGII_BASE_DIR 2^>nul ^| findstr UGII_BASE_DIR') do (
            set "install_dir=%%b"
        )
    )
    
    if defined install_dir (
        if "!install_dir:~-1!"=="\" set "install_dir=!install_dir:~0,-1!"
        
        set /a found_count+=1
        echo.
        echo   ----------------------------------------
        echo   NX Installation #!found_count!
        echo   Registry Key: !nx_key!
        echo   Install Dir: !install_dir!
        
        set "journal_path=!install_dir!\NXBIN\run_journal.exe"
        echo   run_journal: !journal_path!
        
        if exist "!journal_path!" (
            echo   Status: Valid
            if not defined RUN_JOURNAL (
                set "RUN_JOURNAL=!journal_path!"
                echo   Selected as primary
            )
        ) else (
            echo   Status: Invalid - file not found
        )
        echo   ----------------------------------------
    )
)

echo.
exit /b