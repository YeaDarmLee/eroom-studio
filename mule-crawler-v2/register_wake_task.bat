@echo off
rem 크롤러 PC에서 1회 실행. 6시간마다 PC를 깨워 크롤러 실행 후 다시 절전.
cd /d "%~dp0"
set "SD=%~dp0"

rem 기존 상시 실행 scheduler 정리 (시작프로그램 바로가기 삭제 + 실행 중이면 종료)
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\MuleSchedulerV2.lnk" 2>nul
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*scheduler.py*' -and $_.CommandLine -notlike '*--once*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"

rem powercfg 는 관리자 권한 필요
net session >nul 2>&1
if errorlevel 1 (
    echo 관리자 권한으로 다시 실행하세요. 우클릭 - 관리자 권한으로 실행
    pause
    exit /b 1
)

rem 절전 해제 타이머 허용 (전원 연결/배터리 모두)
powercfg /setacvalueindex SCHEME_CURRENT SUB_SLEEP RTCWAKE 1
powercfg /setdcvalueindex SCHEME_CURRENT SUB_SLEEP RTCWAKE 1
rem 깨어날 때 잠금 화면 안 뜨게 (로그인 옵션 "안 함"과 동일 + 화면보호기 로그온 화면 끄기)
powercfg /setacvalueindex SCHEME_CURRENT SUB_NONE CONSOLELOCK 0
powercfg /setdcvalueindex SCHEME_CURRENT SUB_NONE CONSOLELOCK 0
powercfg /setactive SCHEME_CURRENT
reg add "HKCU\Control Panel\Desktop" /v ScreenSaverIsSecure /t REG_SZ /d 0 /f >nul

rem 작업 등록: 로그온 상태에서만 실행(세션 필요), 절전 해제, 놓친 실행은 켜지는 즉시
powershell -NoProfile -Command "$a=New-ScheduledTaskAction -Execute ($env:SD+'run_once_and_sleep.bat') -WorkingDirectory $env:SD; $t=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(2) -RepetitionInterval (New-TimeSpan -Hours 6); $s=New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 3) -MultipleInstances IgnoreNew; Register-ScheduledTask -TaskName 'MuleCrawlerV2Wake' -Action $a -Trigger $t -Settings $s -Force | Out-Null"
if errorlevel 1 (
    echo FAILED to register task
    pause
    exit /b 1
)
echo Task registered: MuleCrawlerV2Wake (2분 뒤 첫 실행, 이후 6시간마다). 끝나면 PC가 절전됩니다.
pause
