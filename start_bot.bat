@echo off
echo ========================================
echo   CryptoNews Telegram Bot - Starting
echo ========================================
echo.

:: Activate virtual environment
if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
) else (
    echo [ERROR] Virtual environment not found. Run setup.bat first!
    pause
    exit /b 1
)

:: Check .env
if not exist .env (
    echo [ERROR] .env file not found. Run setup.bat first!
    pause
    exit /b 1
)

echo Starting bot... Press Ctrl+C to stop.
echo Logs saved to: bot.log
echo.
python bot.py

echo.
echo Bot stopped.
pause
