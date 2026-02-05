"""
Common keyboards for the bot.
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    """
    Main menu keyboard shown after /start.
    """
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📂 Мої проекти", callback_data="menu_my_projects"),
            InlineKeyboardButton("🌐 Всі проекти", callback_data="proj_discover")
        ],
        [InlineKeyboardButton("➕ Створити проект", callback_data="proj_new")],
        [InlineKeyboardButton("❓ Допомога", callback_data="menu_help")]
    ])
