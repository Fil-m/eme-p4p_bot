import logging
import asyncio
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from config.settings import BOT_TOKEN, LOG_LEVEL
from database.database import init_database, create_tables, close_database

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=getattr(logging, LOG_LEVEL)
)
logger = logging.getLogger(__name__)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /start command."""
    await update.message.reply_text(
        "Привіт! Я EME P4P Bot. Я допоможу тобі організувати подію.\n"
        "Використовуй /help, щоб дізнатися більше."
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /help command."""
    await update.message.reply_text(
        "Я можу допомогти тобі:\n"
        "1. Створити проект події\n"
        "2. Розподілити ролі та завдання\n"
        "3. Відстежувати хто що принесе\n"
        "4. Вести фінансовий облік\n\n"
        "Команди:\n"
        "/start - Почати роботу\n"
        "/new - Створити новий проект\n"
        "/projects - Ваші проекти\n"
        "/help - Довідка"
    )

async def main():
    """Main function to start the bot."""
    # Initialize database
    logger.info("Initializing database...")
    init_database()
    await create_tables()
    logger.info("Database initialized successfully")
    
    # Create the Application
    application = ApplicationBuilder().token(BOT_TOKEN).build()

    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))

    # Start the Bot
    logger.info("Starting bot...")
    try:
        await application.run_polling()
    finally:
        # Cleanup on shutdown
        logger.info("Shutting down...")
        await close_database()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped.")
