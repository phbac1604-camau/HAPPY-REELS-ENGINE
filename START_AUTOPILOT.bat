@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ======================================================================
echo   KHOI CHAY HAPPY FACEBOOK REELS AI AUTOPILOT 10.0
echo ======================================================================
start "HappyReelsStudio" python 01_Reels_AI_Studio_Pro.py
echo Da mo Reels AI Studio Pro (bao gom Tab 6: Autopilot 10.0).
echo De chay Scheduler nen (sau khi da bat live_enabled trong scheduler_config.json):
echo   python reels_scheduler.py status
pause
