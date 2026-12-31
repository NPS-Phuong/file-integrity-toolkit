@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 goto use_py
where python >nul 2>nul
if not errorlevel 1 goto use_python
echo Python 3.10 or newer required. No installation was performed.
pause
exit /b 1
:use_py
py -3 QA_LOCAL.py
goto done
:use_python
python QA_LOCAL.py
:done
set "FIT_EXIT=%ERRORLEVEL%"
echo.
echo Exit code %FIT_EXIT%. Open the new FIT-QA-RESULT folder and share QA_REPORT.json.
pause
exit /b %FIT_EXIT%
