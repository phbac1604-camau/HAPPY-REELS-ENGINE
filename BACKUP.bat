@echo off
chcp 65001 >nul
cd /d "%~dp0"
for /f "tokens=2 delims==" %%I in ('wmic os get localdatetime /value') do set dt=%%I
set STAMP=%dt:~0,8%_%dt:~8,6%
set DEST=backups\backup_%STAMP%
mkdir "%DEST%" >nul 2>&1
copy /Y *.py "%DEST%\" >nul 2>&1
copy /Y *.json "%DEST%\" >nul 2>&1
copy /Y *.html "%DEST%\" >nul 2>&1
copy /Y *.md "%DEST%\" >nul 2>&1
copy /Y *.bat "%DEST%\" >nul 2>&1
echo Da sao luu ma nguon va cau hinh vao: %DEST%
pause
