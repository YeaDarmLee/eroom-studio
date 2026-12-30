@echo off
cd /d "%~dp0"
if exist result\running.pid echo stop>result\stop.request
