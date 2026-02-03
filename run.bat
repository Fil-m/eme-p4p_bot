@echo off
echo Starting EME P4P Bot...
echo Checking for environment variables (.env)...
if not exist .env (
    echo [ERROR] .env file not found! Please create it from .env.example
    pause
    exit /b
)

echo.
echo Stopping any running Python processes...
taskkill /F /IM python.exe >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo Previous Python processes stopped.
) else (
    echo No Python processes were running.
)

echo.
echo Running bot with module context...
python -m bot.main

if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Bot crashed or stopped with error code %ERRORLEVEL%
    pause
)
