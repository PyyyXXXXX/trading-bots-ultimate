@echo off
chcp 65001 > nul
echo ========================================
echo 🧠 ADAPTIVE TRADER BOT v1.0
echo ========================================
echo.
echo Остановка существующих процессов Python...
taskkill /F /IM python.exe >nul 2>&1

echo.
echo Запуск Adaptive Trader на порту 5001...
echo.
echo Открыть в браузере: http://localhost:5001
echo.
python app.py

pause

