@echo off
setlocal
rem Use installed Python only; do not trigger runtime-manager installation or dry runs.
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"
set "PYLAUNCHER_ALLOW_INSTALL="
set "PYLAUNCHER_ALWAYS_INSTALL="
set "PYLAUNCHER_DRYRUN="
pushd "%~dp0"
if errorlevel 1 goto folder_error
echo Gekko 2 - local paper workspace
echo.
if not exist "gekko2\local_api.py" goto extract_error
if not exist "dashboard\out\index.html" goto build_error
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
  if not errorlevel 1 goto use_venv
)
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
if not errorlevel 1 goto use_py
python -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
if not errorlevel 1 goto use_python
echo Python 3.11 or newer was not found.
echo Install Python, then run this launcher again. See README.md.
goto failed

:use_venv
if "%~1"=="--check" goto checked
".venv\Scripts\python.exe" -m gekko2.local_api --dashboard dashboard/out --open-browser
goto ended
:use_py
if "%~1"=="--check" goto checked
py -3 -m gekko2.local_api --dashboard dashboard/out --open-browser
goto ended
:use_python
if "%~1"=="--check" goto checked
python -m gekko2.local_api --dashboard dashboard/out --open-browser
goto ended
:checked
echo Ready. Python and the built dashboard are available.
popd
exit /b 0

:extract_error
echo Extract the entire ZIP into a folder before starting.
goto failed
:build_error
echo The built dashboard is missing. Use the friend-test ZIP with dashboard/out.
echo For a source copy, follow the build instructions in README.md.
goto failed
:folder_error
echo Could not open the project folder. Extract the ZIP into a writable local folder.
goto failed_no_popd
:ended
if errorlevel 1 goto failed
echo Gekko launcher finished. Run it again to open your workspace.
popd
exit /b 0
:failed
popd
:failed_no_popd
echo.
echo Gekko 2 did not start. Read the error above.
echo Do not share the temporary pairing key.
if "%~1"=="--check" exit /b 1
if "%~1"=="--no-pause" exit /b 1
pause
exit /b 1
