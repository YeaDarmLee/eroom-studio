@echo off
cd /d "%~dp0"
node index.cjs --watch
if errorlevel 1 pause
