@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 goto python
py -3 setup_linkdrop.py --launch
if errorlevel 1 goto failed
exit /b 0
:python
where python >nul 2>&1
if errorlevel 1 goto missing
python setup_linkdrop.py --launch
if errorlevel 1 goto failed
exit /b 0
:missing
echo Python 3.10 or newer is required.
:failed
pause
exit /b 1
