@echo off
echo Starting EME P4P Bot...
echo Checking for environment variables (.env)...
if not exist .env (
    echo [ERROR] .env file not found! Please create it from .env.example
    pause
    exit /b
)

echo.
echo Running bot with module context...
python -m bot.main

if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Bot crashed or stopped with error code %ERRORLEVEL%
    pause
)
