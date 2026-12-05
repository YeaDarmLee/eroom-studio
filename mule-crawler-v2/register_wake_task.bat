@echo off
rem Run ONCE on the crawler PC as Administrator.
rem Wakes the PC every 6h, runs the crawler, then sleeps again.
cd /d "%~dp0"
set "SD=%~dp0"

net session >nul 2>&1
if errorlevel 1 (
    echo Run as Administrator: right-click this file - Run as administrator
    pause
    exit /b 1
)

rem Remove old always-on scheduler (startup shortcut + running process)
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\MuleSchedulerV2.lnk" 2>nul
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*scheduler.py*' -and $_.CommandLine -notlike '*--once*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"

rem Allow wake timers (AC and battery)
powercfg /setacvalueindex SCHEME_CURRENT SUB_SLEEP RTCWAKE 1
powercfg /setdcvalueindex SCHEME_CURRENT SUB_SLEEP RTCWAKE 1
rem No lock screen on resume (+ screensaver logon screen off)
powercfg /setacvalueindex SCHEME_CURRENT SUB_NONE CONSOLELOCK 0
powercfg /setdcvalueindex SCHEME_CURRENT SUB_NONE CONSOLELOCK 0
powercfg /setactive SCHEME_CURRENT
reg add "HKCU\Control Panel\Desktop" /v ScreenSaverIsSecure /t REG_SZ /d 0 /f >nul

rem Task: runs only while user is logged on (session needed), WakeToRun, catch up missed runs
powershell -NoProfile -Command "$a=New-ScheduledTaskAction -Execute ($env:SD+'run_once_and_sleep.bat') -WorkingDirectory $env:SD; $t=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) -RepetitionInterval (New-TimeSpan -Hours 6); $s=New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 3) -MultipleInstances IgnoreNew; Register-ScheduledTask -TaskName 'MuleCrawlerV2Wake' -Action $a -Trigger $t -Settings $s -Force | Out-Null"
if errorlevel 1 (
    echo FAILED to register task
    pause
    exit /b 1
)
echo Task registered: MuleCrawlerV2Wake. First run in 2 min, then every 6h. PC sleeps after each run.
pause
