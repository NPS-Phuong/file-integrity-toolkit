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
py -3 -m fit
goto done
:use_python
python -m fit
:done
set "FIT_EXIT=%ERRORLEVEL%"
if not "%FIT_EXIT%"=="0" pause
exit /b %FIT_EXIT%
