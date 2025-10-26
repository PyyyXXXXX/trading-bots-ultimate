@echo off
chcp 65001 > nul
echo ======================================
echo 🏆 ULTIMATE AI BOT v1.0 - THE BEST
echo ======================================
taskkill /F /IM python.exe >nul 2>&1
echo Starting on port 5006...
python app.py
pause

