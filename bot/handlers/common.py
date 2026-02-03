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
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE, user: User, **kwargs):
    """
    Handler for the /start command.
    User is automatically registered by the db_session decorator.
    """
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
