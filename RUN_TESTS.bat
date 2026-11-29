@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ======================================================================
echo   CHAY KIEM THU TOAN DIEN HAPPY SOCIAL AI FACTORY 20.0 (28 BAITEST)
echo ======================================================================
python -m unittest discover -s . -p "test_*.py" -v
pause
