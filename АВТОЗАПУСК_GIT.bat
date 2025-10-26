@echo off
chcp 65001 > nul
cls

echo ═══════════════════════════════════════════════════════════
echo 🚀 АВТОМАТИЧЕСКАЯ ЗАГРУЗКА БОТОВ В GITHUB
echo ═══════════════════════════════════════════════════════════
echo.

REM Проверка наличия Git
where git >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo ❌ Git не установлен!
    echo.
    echo Установите Git:
    echo 1. Скачайте: https://git-scm.com/download/win
    echo 2. Или выполните: winget install Git.Git
    echo.
    pause
    exit /b 1
)

echo ✅ Git найден
echo.

REM Запрос URL репозитория
echo ┌────────────────────────────────────────────────────────┐
echo │ Введите URL вашего GitHub репозитория:                 │
echo │ Пример: https://github.com/username/trading-bots       │
echo └────────────────────────────────────────────────────────┘
echo.
set /p REPO_URL="URL: "

if "%REPO_URL%"=="" (
    echo ❌ URL не может быть пустым!
    pause
    exit /b 1
)

echo.
echo 📝 Репозиторий: %REPO_URL%
echo.
echo Продолжить? (Y/N)
set /p CONFIRM="Выбор: "

if /i not "%CONFIRM%"=="Y" (
    echo ❌ Отменено пользователем
    pause
    exit /b 0
)

echo.
echo ═══════════════════════════════════════════════════════════
echo 📦 ШАГ 1/5: Инициализация Git репозитория
echo ═══════════════════════════════════════════════════════════
echo.

REM Проверка существующего .git
if exist .git (
    echo ⚠️  Git уже инициализирован
) else (
    git init
    if %ERRORLEVEL% EQU 0 (
        echo ✅ Git инициализирован
    ) else (
        echo ❌ Ошибка инициализации Git
        pause
        exit /b 1
    )
)

echo.
echo ═══════════════════════════════════════════════════════════
echo 📦 ШАГ 2/5: Добавление файлов
echo ═══════════════════════════════════════════════════════════
echo.

git add .
if %ERRORLEVEL% EQU 0 (
    echo ✅ Файлы добавлены
) else (
    echo ❌ Ошибка добавления файлов
    pause
    exit /b 1
)

echo.
echo ═══════════════════════════════════════════════════════════
echo 📦 ШАГ 3/5: Создание commit
echo ═══════════════════════════════════════════════════════════
echo.

git commit -m "🎉 Initial: 7 Trading Bots + GitHub Actions Automation"
if %ERRORLEVEL% EQU 0 (
    echo ✅ Commit создан
) else (
    echo ⚠️  Возможно, нечего коммитить (или уже закоммичено)
)

echo.
echo ═══════════════════════════════════════════════════════════
echo 📦 ШАГ 4/5: Подключение к GitHub
echo ═══════════════════════════════════════════════════════════
echo.

REM Проверка существующего remote
git remote get-url origin >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo ⚠️  Remote origin уже существует
    echo Текущий URL:
    git remote get-url origin
    echo.
    echo Хотите изменить? (Y/N)
    set /p CHANGE_REMOTE="Выбор: "
    if /i "%CHANGE_REMOTE%"=="Y" (
        git remote remove origin
        git remote add origin %REPO_URL%
        echo ✅ Remote обновлен
    )
) else (
    git remote add origin %REPO_URL%
    if %ERRORLEVEL% EQU 0 (
        echo ✅ Remote добавлен
    ) else (
        echo ❌ Ошибка добавления remote
        pause
        exit /b 1
    )
)

echo.
echo ═══════════════════════════════════════════════════════════
echo 📦 ШАГ 5/5: Загрузка в GitHub
echo ═══════════════════════════════════════════════════════════
echo.

git branch -M main
echo ✅ Ветка main установлена
echo.

echo Загрузка файлов в GitHub...
git push -u origin main
if %ERRORLEVEL% EQU 0 (
    echo.
    echo ═══════════════════════════════════════════════════════════
    echo ✅ УСПЕШНО! КОД ЗАГРУЖЕН В GITHUB!
    echo ═══════════════════════════════════════════════════════════
    echo.
    echo 📊 Что дальше:
    echo.
    echo 1. Зайдите на GitHub: %REPO_URL%
    echo 2. Settings → Actions → General
    echo 3. Workflow permissions: Read and write permissions
    echo 4. [Save]
    echo.
    echo 5. ОПЦИОНАЛЬНО: Запустить сейчас
    echo    Actions → "🤖 Auto Develop Trading Bots"
    echo    → [Run workflow] → all → [Run workflow]
    echo.
    echo 6. Или ждать автоматического запуска через 6 часов
    echo.
    echo ═══════════════════════════════════════════════════════════
    echo 🎉 АВТОМАТИЗАЦИЯ АКТИВИРОВАНА!
    echo ═══════════════════════════════════════════════════════════
) else (
    echo.
    echo ═══════════════════════════════════════════════════════════
    echo ❌ ОШИБКА ЗАГРУЗКИ
    echo ═══════════════════════════════════════════════════════════
    echo.
    echo Возможные причины:
    echo 1. Неправильный URL репозитория
    echo 2. Нет прав доступа (нужна авторизация)
    echo 3. Репозиторий не пустой
    echo.
    echo Решение:
    echo.
    echo ВАРИАНТ A: Авторизация через GitHub CLI
    echo    gh auth login
    echo    (затем повторите загрузку)
    echo.
    echo ВАРИАНТ B: Используйте Personal Access Token
    echo    1. GitHub → Settings → Developer settings
    echo    2. Personal access tokens → Generate new token
    echo    3. Используйте токен вместо пароля
    echo.
    echo ВАРИАНТ C: Создайте пустой репозиторий
    echo    Убедитесь что не ставили галочки при создании
    echo.
    echo ═══════════════════════════════════════════════════════════
)

echo.
pause

