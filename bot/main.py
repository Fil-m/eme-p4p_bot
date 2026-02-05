import logging
import asyncio
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters
from config.settings import BOT_TOKEN, LOG_LEVEL
from database.database import init_database, create_tables, close_database
from bot.handlers.common import start, help_command, help_callback, start_menu_callback, unknown_command
from bot.handlers.project import new_project_handler, projects_list

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=getattr(logging, LOG_LEVEL)
)
logger = logging.getLogger(__name__)

async def post_init(application):
    """
    Hook to initialize database tables after the application is created.
    """
    logger.info("Running post_init: Creating database tables...")
    await create_tables()
    logger.info("Database tables verified.")

    # Attach Telegram Log Handler
    from bot.utils.logger import TelegramLogHandler
    from config.settings import OWNER_ID
    
    if OWNER_ID:
        tg_handler = TelegramLogHandler(application.bot)
        # Attach to the root logger or specific loggers
        root_logger = logging.getLogger()
        root_logger.addHandler(tg_handler)
        logger.info(f"Telegram Error Reporting enabled for Owner ID: {OWNER_ID}")
    else:
        logger.warning("OWNER_ID not set. Telegram Error Reporting disabled.")

def main():
    """Main function to start the bot."""
    # Step 1: Initialize database engine
    logger.info("Initializing database engine...")
    init_database()
    
    # Step 2: Build the Application
    # We use post_init to handle async table creation
    application = ApplicationBuilder().token(BOT_TOKEN).post_init(post_init).build()

    # Step 3: Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("projects", projects_list))
    application.add_handler(new_project_handler)

    # Callback handlers
    from bot.handlers.project import (
        view_project_dashboard, view_project_management, 
        view_add_category, handle_std_category, 
        add_item_handler, view_project_items,
        view_basket, add_to_basket_action, clear_basket_action, basket_confirm_action,
        view_user_claims, claim_done_action, verify_claim_action, add_contrib_handler,
        view_project_info, view_project_stats, view_project_share, edit_project_handler,
        view_delete_list, item_delete_action, view_project_settings,
        add_category_handler, discover_projects_list, join_project_action,
        projects_list_callback, view_claim_info, ask_delete_project, confirm_delete_project
    )
    from telegram.ext import CallbackQueryHandler
    
    application.add_handler(CommandHandler("explore", discover_projects_list))
    
    application.add_handler(add_category_handler)
    application.add_handler(add_item_handler)
    application.add_handler(add_contrib_handler)
    application.add_handler(edit_project_handler)
    application.add_handler(CallbackQueryHandler(discover_projects_list, pattern="^proj_discover$"))
    application.add_handler(CallbackQueryHandler(join_project_action, pattern="^proj_join_"))
    application.add_handler(CallbackQueryHandler(view_project_dashboard, pattern="^proj_view_"))
    application.add_handler(CallbackQueryHandler(view_project_management, pattern="^proj_manage_"))
    application.add_handler(CallbackQueryHandler(view_add_category, pattern="^cat_add_"))
    application.add_handler(CallbackQueryHandler(handle_std_category, pattern="^cat_std_"))
    application.add_handler(CallbackQueryHandler(view_delete_list, pattern="^item_del_list_"))
    application.add_handler(CallbackQueryHandler(item_delete_action, pattern=r"^item_del_\d+_\d+$"))
    application.add_handler(CallbackQueryHandler(view_project_items, pattern="^proj_items_"))
    application.add_handler(CallbackQueryHandler(view_basket, pattern="^proj_basket_"))
    application.add_handler(CallbackQueryHandler(add_to_basket_action, pattern="^basket_add_"))
    application.add_handler(CallbackQueryHandler(clear_basket_action, pattern="^basket_clear_"))
    application.add_handler(CallbackQueryHandler(basket_confirm_action, pattern="^basket_confirm_"))
    application.add_handler(CallbackQueryHandler(view_user_claims, pattern="^proj_claims_"))
    application.add_handler(CallbackQueryHandler(claim_done_action, pattern="^claim_done_"))
    application.add_handler(CallbackQueryHandler(verify_claim_action, pattern="^claim_verify_"))
    application.add_handler(CallbackQueryHandler(view_project_info, pattern="^proj_info_"))
    application.add_handler(CallbackQueryHandler(view_project_stats, pattern="^proj_stats_"))
    application.add_handler(CallbackQueryHandler(view_project_share, pattern="^proj_share_"))
    
    application.add_handler(CallbackQueryHandler(view_project_settings, pattern="^proj_settings_"))
    
    # New handlers
    application.add_handler(CallbackQueryHandler(projects_list_callback, pattern="^proj_list$"))
    application.add_handler(CallbackQueryHandler(projects_list_callback, pattern="^menu_my_projects$")) # Reuse projects_list_callback for main menu
    application.add_handler(CallbackQueryHandler(view_claim_info, pattern="^claim_info_"))
    application.add_handler(CallbackQueryHandler(help_callback, pattern="^menu_help$"))
    application.add_handler(CallbackQueryHandler(start_menu_callback, pattern="^start_menu$"))
    
    # Project deletion
    application.add_handler(CallbackQueryHandler(ask_delete_project, pattern="^proj_delete_ask_"))
    application.add_handler(CallbackQueryHandler(confirm_delete_project, pattern="^proj_delete_confirm_"))
    
    # Generic callback to close messages
    async def close_callback(update, context):
        await update.callback_query.answer()
        await update.callback_query.message.delete()
        
    async def close_callback(update, context):
        await update.callback_query.answer()
        await update.callback_query.message.delete()
        
    application.add_handler(CallbackQueryHandler(close_callback, pattern="^proj_close$"))

    # Fallback for unknown commands - MUST be last
    # This filter captures commands in private chats or groups where bot is mentioned/admin
    application.add_handler(MessageHandler(filters.COMMAND, unknown_command))

    # Step 4: Start the Bot
    logger.info("Starting bot polling...")
    application.run_polling()
    # Note: run_polling handles its own event loop and shutdown

if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot signal received, stopping...")
