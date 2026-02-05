"""
Common bot handlers like /start and /help.
"""

import logging
from telegram import Update
from telegram.ext import ContextTypes

from bot.middleware.db import db_session
from database.models import User

logger = logging.getLogger(__name__)

@db_session
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE, user: User, session=None, **kwargs):
    """
    Handler for the /start command.
    User is automatically registered by the db_session decorator.
    """
    args = context.args
    if args:
        invite_code = args[0]
        from database.crud import get_project_by_invite_code, add_project_participant
        
        project = await get_project_by_invite_code(session, invite_code)
        if project:
            # Register user as participant
            await add_project_participant(session, project.id, user.id)
            # Explicitly commit to ensure the participant is saved
            await session.commit()
            
            # For now, let's just use the dashboard's logic but send it as a fresh message
            from bot.keyboards.project import get_project_dashboard_keyboard
            from bot.utils.helpers import format_datetime, escape_markdown
            from database.crud import get_project_financial_stats, get_project_claims, get_user_basket
            from database.models import ClaimStatus
            
            stats = await get_project_financial_stats(session, project.id)
            basket_items = await get_user_basket(session, user.id)
            basket_count = len(basket_items)
            
            total_items_count = sum(len(c.items) for c in project.categories)
            verified_claims = await get_project_claims(session, project.id, status=ClaimStatus.VERIFIED)
            
            progress = 0
            if total_items_count > 0:
                progress = int((len(verified_claims) / total_items_count) * 100)
            
            from bot.utils.helpers import format_money
            
            text = (
                f"🎉 **{escape_markdown(project.title)}**\n"
                f"📅 Дата: {format_datetime(project.event_date)}\n"
                f"👤 Створив: {escape_markdown(project.creator.first_name)}\n"
                f"🔑 Код: `{project.invite_code}`\n\n"
                f"━━━━━━━━━━━━━━━━━\n"
                f"📊 **ПРОГРЕС**\n"
                f"Завдань: {progress}%\n"
                f"Зібрано: {format_money(stats['total_contributions'])}\n"
                f"Витрачено (підтв.): {format_money(stats['total_verified_purchases'])}\n"
                f"━━━━━━━━━━━━━━━━━\n"
            )
            
            if total_items_count == 0:
                text += "📦 Жодних елементів ще не додано."
                
            await update.message.reply_text(
                text,
                parse_mode="Markdown",
                reply_markup=get_project_dashboard_keyboard(project.id, project.creator_id == user.id, basket_count)
            )
            return

        elif invite_code.startswith("item_add_"):
            # Deep link to add item wizard
            project_id = int(invite_code.split("_")[-1])
            # We need to trigger the ConversationHandler. 
            # Ideally we would call the entry point directly, BUT context.args/update matching is tricky.
            # A simpler way: Manually trigger the "start_add_item" logic by mocking a callback or just calling it?
            # Calling it directly requires 'update' to look like a CallbackQuery usually, or we adapt the handler.
            
            # ADAPTER: The start_add_item handler expects a CallbackQuery.
            # We can't easily fake it here without robust mocking.
            # ALTERNATIVE: Send a message with a specific button that the user clicks to "Confirm Start"?
            # OR: We adapt start_add_item to handle Message updates too (from /start deep link).
            
            # Let's try adapting start_add_item (and others) to accept Message updates if we change them. 
            # But they are inside ConversationHandlers using CallbackQueryHandler entry points.
            
            # Strategy: Send a "Click to start" button that triggers the actual conversation entry point.
            # This is safest.
            keyboard = [[InlineKeyboardButton("🚀 Почати додавання", callback_data=f"item_add_{project_id}")]]
            await update.message.reply_text(
                "Ти перейшов для додавання предмету. Натисни кнопку, щоб почати:",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return

        elif invite_code.startswith("cat_custom_"):
            project_id = int(invite_code.split("_")[-1])
            keyboard = [[InlineKeyboardButton("🚀 Створити категорію", callback_data=f"cat_custom_{project_id}")]]
            await update.message.reply_text(
                "Ти перейшов для створення категорії. Натисни кнопку:",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return

        elif invite_code.startswith("contrib_add_"):
            project_id = int(invite_code.split("_")[-1])
            keyboard = [[InlineKeyboardButton("🚀 Зробити внесок", callback_data=f"contrib_add_{project_id}")]]
            await update.message.reply_text(
                "Ти перейшов для фінансового внеску. Натисни кнопку:",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return

        else:
            await update.message.reply_text("❌ Проект за цим кодом не знайдено.")
            return

    pass # Removed old text block to replace with new one
    
    from bot.keyboards.common import get_main_menu_keyboard
    
    await update.message.reply_text(
        f"Привіт, {user.first_name}! 👋\n\n"
        "Я **EME P4P Bot** — твій персональний помічник для організації спільних подій.\n\n"
        "Ти можеш створювати проекти, розподіляти завдання та вести бюджет.\n"
        "Обери дію в меню нижче:",
        parse_mode="Markdown",
        reply_markup=get_main_menu_keyboard()
    )

async def my_projects_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Wrapper to call projects_list from callback."""
    # We need to manually call the handler logic or reuse existing functions
    # Since projects_list signature expects user/session from decorator, we can't call it directly easily 
    # without the decorator. But we can register projects_list_callback in main.py which IS decorated.
    # So here we might just need the help_callback or similar simple ones.
    # Actually, for consistency, let's keep handlers together.
    pass 

async def help_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback for help button."""
    query = update.callback_query
    await query.answer()
    
    await query.edit_message_text(
        "🆘 **Довідка EME P4P Bot**\n\n"
        "**Основні команди:**\n"
        "/start — Головне меню\n"
        "/new — Створити новий проект\n"
        "/projects — Мої проекти\n"
        "/explore — Всі проекти\n\n"
        "**Як це працює?**\n"
        "1. Створюєш проект\n"
        "2. Додаєш категорії та предмети\n"
        "3. Запрошуєш друзів кодом\n"
        "4. Кожен обирає завдання\n",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data="start_menu")]])
    )

async def start_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Return to start menu."""
    query = update.callback_query
    await query.answer()
    
    from bot.keyboards.common import get_main_menu_keyboard
    
    # We don't have user object here easily unless passed, but safe to use simple text
    await query.edit_message_text(
        "Я **EME P4P Bot**. Обери дію в меню нижче:",
        parse_mode="Markdown",
        reply_markup=get_main_menu_keyboard()
    )

async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Answers to unknown commands."""
    from bot.keyboards.common import get_main_menu_keyboard
    
    await update.message.reply_text(
        "🤔 Я не знаю такої команди.\n"
        "Спробуй скористатися меню:",
        parse_mode="Markdown",
        reply_markup=get_main_menu_keyboard()
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /help command."""
    await update.message.reply_text(
        "🆘 **Довідка EME P4P Bot**\n\n"
        "**Основні команди:**\n"
        "/start — Перезапустити бота та отримати вітання\n"
        "/new — Створити новий проект події\n"
        "/projects — Переглянути список твоїх проектів\n"
        "/explore — Переглянути всі проекти\n"
        "/help — Показати це повідомлення\n\n"
        "**Як це працює?**\n"
        "1. Створюєш проект через /new\n"
        "2. Додаєш категорії та предмети (їжа, речі, ролі)\n"
        "3. Ділишся кодом запрошення з друзями\n"
        "4. Кожен обирає, що він бере на себе\n"
        "5. Разом спостерігаєте за прогресом! 🚀",
        parse_mode="Markdown"
    )
