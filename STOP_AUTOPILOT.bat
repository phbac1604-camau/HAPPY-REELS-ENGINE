@echo off
chcp 65001 >nul
echo ======================================================================
echo   DUNG KHAN CAP / TAT TIEN TRINH AUTOPILOT
echo ======================================================================
taskkill /FI "WINDOWTITLE eq HappyReelsStudio*" /F >nul 2>&1
wmic process where "CommandLine like '%%reels_scheduler.py%%'" call terminate >nul 2>&1
echo Da gui lenh dung tien trinh Studio va Scheduler.
pause
