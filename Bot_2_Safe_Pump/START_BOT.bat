@echo off
chcp 65001 > nul
echo ========================================
echo 💰 SAFE PUMP BOT v1.0 (Multi-Stage Growth)
echo ========================================
echo.
echo Stopping existing Python processes...
taskkill /F /IM python.exe >nul 2>&1

echo.
echo Starting Safe Pump Bot on port 5002...
echo.
echo Open in browser: http://localhost:5002
echo.
python app.py

pause

