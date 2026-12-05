@echo off
rem Called by Task Scheduler after wake: wait for network, run crawler once, then sleep.
rem If hibernate is enabled, SetSuspendState hibernates instead. Both resume via wake timer.
cd /d "%~dp0"
timeout /t 60 /nobreak >nul
python scheduler.py --once
rundll32.exe powrprof.dll,SetSuspendState 0,1,0
