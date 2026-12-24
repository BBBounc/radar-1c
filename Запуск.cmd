@echo off
cd /d "%~dp0"
set "NODE=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe"
if not exist "%NODE%" set "NODE=node"
start "" /b "%NODE%" -e "setTimeout(()=>require('child_process').execFile('explorer.exe',['http://127.0.0.1:18761/']),1200)"
"%NODE%" app.cjs
if errorlevel 1 pause
