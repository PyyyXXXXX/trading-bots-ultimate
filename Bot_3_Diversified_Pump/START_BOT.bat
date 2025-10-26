@echo off
chcp 65001 > nul
echo ======================================
echo 🎯 DIVERSIFIED PUMP BOT v1.0
echo ======================================
taskkill /F /IM python.exe >nul 2>&1
echo Starting on port 5003...
python app.py
pause

