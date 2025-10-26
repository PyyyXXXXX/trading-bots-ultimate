@echo off
chcp 65001 > nul
echo ======================================
echo 🤖 ML TRADER BOT v1.0
echo ======================================
taskkill /F /IM python.exe >nul 2>&1
echo Starting on port 5005...
python app.py
pause

