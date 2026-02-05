#!/bin/bash

# EME P4P Bot - Termux Setup & Run Script
# This script sets up the environment and runs the bot on Android via Termux.

echo "🚀 EME P4P Bot Manager"
echo "--------------------------------"

# 1. Update Packages & Install Dependencies
echo "📦 Checking system dependencies..."
pkg update -y
pkg install -y python git rust binutils libjpeg-turbo freetype clang make

# 2. Setup Python Virtual Environment
if [ ! -d "venv" ]; then
    echo "🐍 Creating virtual environment..."
    python -m venv venv
fi

# Activate venv
source venv/bin/activate

# 3. Install Python Dependencies
echo "📥 Installing python libraries..."
pip install --upgrade pip
# Check if requirements.txt exists
if [ -f "requirements.txt" ]; then
    pip install -r requirements.txt
else
    echo "⚠️ requirements.txt not found! Please ensure you are in the project root."
    exit 1
fi

# 4. Configure Environment
if [ ! -f ".env" ]; then
    echo "⚙️ Configuration (.env) missing."
    echo "--------------------------------"
    echo "Please enter your Telegram Bot Token:"
    read -r BOT_TOKEN
    
    echo "Please enter your Telegram User ID (for error logs):"
    read -r OWNER_ID
    
    echo "BOT_TOKEN=$BOT_TOKEN" > .env
    echo "OWNER_ID=$OWNER_ID" >> .env
    echo "DATABASE_URL=sqlite+aiosqlite:///data/eme_p4p.db" >> .env
    echo "LOG_LEVEL=INFO" >> .env
    
    echo "✅ Configuration saved!"
fi

# 5. Run the Bot
echo "🤖 Starting Bot..."
echo "--------------------------------"
echo "Logs will be saved to bot.log"
echo "Press Ctrl+C to stop."

# Run with output redirection to file AND terminal (tee not always avail, simple append)
# We use python -m bot.main to run as module
python -m bot.main >> bot.log 2>&1
