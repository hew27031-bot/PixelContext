@echo off
setlocal DisableDelayedExpansion
set "PX_EXE=%~dp0.venv\Scripts\python.exe"
if defined PIXEL_PYTHON set "PX_EXE=%PIXEL_PYTHON%"
if not exist "%PX_EXE%" goto needpython
for %%I in ("%~dp0.") do set "PX_PROJECT=%%~fI"
if not "%~1"=="" set "PX_PROJECT=%~f1"
if not exist "%PX_PROJECT%\." (
    echo Please drop an existing project folder onto Start.cmd.
    pause
    exit /b 2
)
"%PX_EXE%" -I -B -X utf8 -c "import sys, tkinter, PIL; sys.exit(0 if sys.version_info[:2]==(3,12) and sys.maxsize>2**32 else 1)"
if errorlevel 1 goto needpython
"%PX_EXE%" -I -B -X utf8 "%~dp0Runtime\start319.py" studio --project "%PX_PROJECT%"
if errorlevel 1 (
    echo PixelContext could not start. See the setup instructions in README.md.
    pause
    exit /b 1
)
exit /b 0

:needpython
echo Run Setup.cmd first or point PIXEL_PYTHON to a 64-bit Python 3.12 with Tk and Pillow.
pause
exit /b 1
