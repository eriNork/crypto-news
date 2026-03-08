@echo off
echo ========================================
echo   CryptoNews Telegram Bot - Setup
echo ========================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found! Install Python 3.11+ from https://python.org
    pause
    exit /b 1
)

echo [1/3] Creating virtual environment...
python -m venv venv
call venv\Scripts\activate.bat

echo [2/3] Installing dependencies...
pip install -r requirements.txt

echo [3/3] Setting up .env file...
if not exist .env (
    copy .env.example .env
    echo.
    echo [!] .env file created. Please fill in your API keys!
    echo [!] Open .env file and add your tokens.
) else (
    echo [!] .env already exists, skipping.
)

echo.
echo ========================================
echo   Setup complete!
echo
echo   Next steps:
echo   1. Edit .env file with your API keys
echo   2. Run: start_bot.bat
echo ========================================
pause
