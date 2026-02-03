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

        else:
            await update.message.reply_text("❌ Проект за цим кодом не знайдено.")
            return

    await update.message.reply_text(
        f"Привіт, {user.first_name}! 👋\n\n"
        "Я **EME P4P Bot** — твій персональний помічник для організації спільних подій.\n\n"
        "З моєю допомогою ти можеш:\n"
        "• 🏗️ Створювати проекти подій\n"
        "• 👥 Розподіляти ролі та завдання\n"
        "• 📦 Складати списки продуктів та речей\n"
        "• 💰 Вести спільний бюджет\n"
        "• ✅ Контролювати виконання завдань\n\n"
        "Щоб розпочати, натисни /new для створення проекту або /help для довідки.",
        parse_mode="Markdown"
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for the /help command."""
    await update.message.reply_text(
        "🆘 **Довідка EME P4P Bot**\n\n"
        "**Основні команди:**\n"
        "/start — Перезапустити бота та отримати вітання\n"
        "/new — Створити новий проект події\n"
        "/projects — Переглянути список твоїх проектів\n"
        "/help — Показати це повідомлення\n\n"
        "**Як це працює?**\n"
        "1. Створюєш проект через /new\n"
        "2. Додаєш категорії та предмети (їжа, речі, ролі)\n"
        "3. Ділишся кодом запрошення з друзями\n"
        "4. Кожен обирає, що він бере на себе\n"
        "5. Разом спостерігаєте за прогресом! 🚀",
        parse_mode="Markdown"
    )
