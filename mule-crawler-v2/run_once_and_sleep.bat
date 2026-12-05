@echo off
rem 작업 스케줄러가 깨운 뒤 호출: 네트워크 대기 -> 크롤러 1회 -> 절전
cd /d "%~dp0"
timeout /t 60 /nobreak >nul
python scheduler.py --once
rem 절전 (최대 절전이 켜져 있으면 최대 절전으로 들어감). 둘 다 wake timer로 깨어남
rundll32.exe powrprof.dll,SetSuspendState 0,1,0
