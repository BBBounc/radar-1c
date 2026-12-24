@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
if not exist ".venv\Scripts\python.exe" goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
"%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /out:Radar.exe Radar.cs
if errorlevel 1 goto fail
echo Radar.exe ready
exit /b 0
:fail
echo Check Python 3.12 and .NET Framework compiler.
pause
exit /b 1
