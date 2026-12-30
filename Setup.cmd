@echo off
setlocal DisableDelayedExpansion
echo PixelContext 3.19.0 for Windows x64
echo Creates a local .venv and installs Pillow using pip.
echo You need Python 3.12 x64 with Tk and an internet connection.
set "PX_EXE=%~dp0.venv\Scripts\python.exe"
if exist "%PX_EXE%" goto check
py -3.12 -I -B -c "import sys, tkinter; sys.exit(0 if sys.version_info[:2]==(3,12) and sys.maxsize>2**32 else 1)"
if errorlevel 1 goto needpython
py -3.12 -I -B -m venv "%~dp0.venv"
if errorlevel 1 goto failure
:check
"%PX_EXE%" -I -B -c "import sys, tkinter; sys.exit(0 if sys.version_info[:2]==(3,12) and sys.maxsize>2**32 and sys.prefix!=sys.base_prefix else 1)"
if errorlevel 1 goto needpython
"%PX_EXE%" -I -B -m pip --disable-pip-version-check install --only-binary=:all: -r "%~dp0requirements.txt"
if errorlevel 1 goto failure
"%PX_EXE%" -I -B -X utf8 "%~dp0Runtime\start319.py" --version
if errorlevel 1 goto failure
echo Ready. Launch Start.cmd or drop a project folder on it.
pause
exit /b 0

:needpython
echo Install Python 3.12 x64 with Tk and the py launcher, then retry.
pause
exit /b 1

:failure
echo Setup failed. See README.md for manual steps.
pause
exit /b 1
