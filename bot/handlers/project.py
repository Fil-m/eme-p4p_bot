"""
Handlers for project creation and management.
"""

import logging
from datetime import datetime
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, MessageHandler, filters, CallbackQueryHandler

from bot.middleware.db import db_session
from bot.utils.helpers import generate_invite_code
from database.models import User, Project
from database.crud import create_project

logger = logging.getLogger(__name__)

# Conversation states
TITLE, DESCRIPTION, DATE = range(3)

@db_session
async def start_new_project(update: Update, context: ContextTypes.DEFAULT_TYPE, user: User, **kwargs):
    """Starts the project creation wizard."""
    await update.message.reply_text(
        "✨ **Створення нового проекту**\n\n"
        "Давай дамо назву твоїй подій (наприклад: *Шашлики на природі* або *День народження*).",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove()
    )
    return TITLE

async def get_title(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Saves the title and asks for a description."""
    title = update.message.text
    context.user_data['project_title'] = title
    
    reply_keyboard = [['/skip']]
    await update.message.reply_text(
        f"Чудова назва: **{title}**! ✅\n\n"
        "Тепер додай короткий опис події (що планується, де, якісь особливі умови).\n\n"
        "Якщо не хочеш додавати опис, натисни /skip.",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=True, resize_keyboard=True)
    )
    return DESCRIPTION

async def get_description(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Saves the description and asks for a date."""
    description = update.message.text
    context.user_data['project_description'] = description if description != '/skip' else None
    
    reply_keyboard = [['/skip']]
    await update.message.reply_text(
        "Опис збережено! 📝\n\n"
        "Коли відбудеться ця подія? Введи дату у форматі `ДД.ММ.РРРР` (наприклад: `15.05.2026`).\n\n"
        "Якщо дата ще не відома, натисни /skip.",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardMarkup(reply_keyboard, one_time_keyboard=True, resize_keyboard=True)
    )
    return DATE

@db_session
async def get_date_and_finish(update: Update, context: ContextTypes.DEFAULT_TYPE, user: User, session=None, **kwargs):
    """Saves the date, creates the project and finishes the wizard."""
    date_text = update.message.text
    event_date = None
    
    if date_text != '/skip':
        try:
            event_date = datetime.strptime(date_text, "%d.%m.%Y")
        except ValueError:
            await update.message.reply_text(
                "❌ Неправильний формат дати. Спробуй ще раз (`ДД.ММ.РРРР`) або натисни /skip."
            )
            return DATE

    title = context.user_data['project_title']
    description = context.user_data['project_description']
    invite_code = generate_invite_code()
    
    # Save project to DB
    project = await create_project(
        session,
        creator_id=user.id,
        title=title,
        invite_code=invite_code,
        description=description,
        event_date=event_date
    )
    
    await update.message.reply_text(
        f"🎉 **Проект успішно створено!**\n\n"
        f"📌 Назва: **{title}**\n"
        f"🔑 Код запрошення: `{invite_code}`\n\n"
        "Тепер ти можеш додати категорії та предмети через меню проекту.\n"
        "Викликай /projects, щоб побачити свої проекти.",
        parse_mode="Markdown",
        reply_markup=ReplyKeyboardRemove()
    )
    
    context.user_data.clear()
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancels the conversation."""
    await update.message.reply_text(
        "❌ Створення проекту скасовано.",
        reply_markup=ReplyKeyboardRemove()
    )
    context.user_data.clear()
    return ConversationHandler.END

@db_session
async def projects_list(update: Update, context: ContextTypes.DEFAULT_TYPE, user: User, session=None, **kwargs):
    """Shows the list of user's projects with inline buttons."""
    from database.crud import get_user_projects
    from bot.keyboards.project import get_projects_list_keyboard
    
    projects = await get_user_projects(session, user.id)
    
    if not projects:
        await update.message.reply_text(
            "У тебе ще немає створених проектів. 🕸️\n\n"
            "Використовуй /new, щоб створити свій перший проект!",
            parse_mode="Markdown"
        )
        return

    text = "📂 **Твої проекти:**\n\nОбери проект для перегляду та керування:"
    
    await update.message.reply_text(
        text, 
        parse_mode="Markdown",
        reply_markup=get_projects_list_keyboard(projects)
    )

@db_session
async def view_project_dashboard(update: Update, context: ContextTypes.DEFAULT_TYPE, user: User, session=None, **kwargs):
    """
    Shows the project dashboard when a project is selected from the list.
    Callback data: proj_view_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    
    from database.crud import get_project_by_id
    from bot.keyboards.project import get_project_dashboard_keyboard
    from bot.utils.helpers import format_datetime
    
    project = await get_project_by_id(session, project_id)
    
    if not project:
        await query.edit_message_text("❌ Проект не знайдено.")
        return

    from bot.utils.helpers import escape_markdown
    
    # Check if user is creator (or has organizer role - to be implemented)
    is_creator = project.creator_id == user.id
    
    # Get basket count (to be implemented)
    basket_count = 0 
    
    text = (
        f"🎉 **{escape_markdown(project.title)}**\n"
        f"📅 Дата: {format_datetime(project.event_date)}\n"
        f"👤 Створив: {escape_markdown(project.creator.first_name)}\n"
        f"🔑 Код: `{project.invite_code}`\n\n"
        f"━━━━━━━━━━━━━━━━━\n"
        f"📊 **ПРОГРЕС**\n"
        f"Виконано: 0%\n"
        f"Зібрано: 0 грн\n"
        f"━━━━━━━━━━━━━━━━━\n"
    )
    
    # Add dummy category summary for now
    text += "📦 Жодних елементів ще не додано."
    
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=get_project_dashboard_keyboard(project_id, is_creator, basket_count)
    )

@db_session
async def view_project_management(update: Update, context: ContextTypes.DEFAULT_TYPE, user: User, session=None, **kwargs):
    """
    Shows the management menu for the project.
    Callback data: proj_manage_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    
    from bot.keyboards.project import get_project_management_keyboard
    
    await query.edit_message_text(
        "⚙️ **Керування проектом**\n\nОбери дію:",
        parse_mode="Markdown",
        reply_markup=get_project_management_keyboard(project_id)
    )

@db_session
async def view_add_category(update: Update, context: ContextTypes.DEFAULT_TYPE, **kwargs):
    """
    Shows the standard category selection menu.
    Callback data: cat_add_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    
    from bot.keyboards.project import get_standard_categories_keyboard
    
    await query.edit_message_text(
        "📁 **Додавання категорії**\n\n"
        "Обери шаблон або створи свою кастомну категорію:",
        parse_mode="Markdown",
        reply_markup=get_standard_categories_keyboard(project_id)
    )

@db_session
async def handle_std_category(update: Update, context: ContextTypes.DEFAULT_TYPE, session=None, **kwargs):
    """
    Handles selection of a standard category.
    Callback data: cat_std_{project_id}_{std_index}
    """
    query = update.callback_query
    await query.answer()
    
    parts = query.data.split("_")
    project_id = int(parts[2])
    std_index = int(parts[3])
    
    from database.models import CategoryType
    from database.crud import create_category
    from bot.keyboards.project import get_project_management_keyboard
    
    standards = [
        ("🍖 Їжа", CategoryType.FOOD),
        ("🍺 Напої", CategoryType.DRINKS),
        ("🔧 Обладнання", CategoryType.EQUIPMENT),
        ("🔥 Витратні матеріали", CategoryType.CONSUMABLES),
        ("🎮 Розваги", CategoryType.ENTERTAINMENT),
        ("👥 Ролі", CategoryType.ROLES),
        ("💪 Завдання", CategoryType.TASKS),
        ("🚗 Логістика", CategoryType.LOGISTICS),
        ("💰 Додаткові витрати", CategoryType.FINANCES)
    ]
    
    name, cat_type = standards[std_index]
    icon = name.split()[0]
    plain_name = " ".join(name.split()[1:])
    
    # Create category in DB
    await create_category(
        session,
        project_id=project_id,
        name=plain_name,
        category_type=cat_type,
        icon=icon,
        is_custom=False
    )
    
    await query.edit_message_text(
        f"✅ Категорію **{name}** успішно додано!",
        parse_mode="Markdown",
        reply_markup=get_project_management_keyboard(project_id)
    )

@db_session
async def view_project_items(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Shows all items in the project grouped by categories.
    Callback data: proj_items_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    
    from database.crud import get_project_by_id, get_category_items
    from bot.utils.helpers import format_quantity, format_money
    from bot.keyboards.project import get_project_dashboard_keyboard
    
    project = await get_project_by_id(session, project_id)
    
    if not project:
        await query.edit_message_text("❌ Проект не знайдено.")
        return

    if not project.categories:
        await query.edit_message_text(
            "📦 **Предмети проекту**\n\nУ цьому проекті ще немає жодного предмету чи завдання.",
            reply_markup=get_project_dashboard_keyboard(project_id, project.creator_id == user.id)
        )
        return

    text = f"📦 **Предмети проекту: {project.title}**\n\n"
    
    for category in project.categories:
        items = await get_category_items(session, category.id)
        
        text += f"{category.icon} **{category.name}**\n"
        if not items:
            text += "  _Поки що порожньо_\n"
        else:
            for item in items:
                status_icon = "⚪"
                if item.status == "claimed":
                    status_icon = "⏳"
                elif item.status == "completed":
                    status_icon = "✅"
                
                qty_str = format_quantity(item.quantity_total, item.quantity_unit) if item.quantity_total > 0 else ""
                cost_str = f" (~{format_money(item.estimated_cost)})" if item.estimated_cost > 0 else ""
                
                text += f"  {status_icon} {item.name}"
                if qty_str or cost_str:
                    text += f" — {qty_str}{cost_str}"
                text += "\n"
        text += "\n"

    # Navigation buttons
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    keyboard = [
        [InlineKeyboardButton("➕ Додати предмет", callback_data=f"item_add_{project_id}")],
        [InlineKeyboardButton("🔙 Назад до дашборду", callback_data=f"proj_view_{project_id}")]
    ]
    
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# State for Item Addition
CAT_SELECT, ITEM_NAME, ITEM_DETAILS, VERIFY_SELECT = range(3, 7)

@db_session
async def start_add_item(update: Update, context: ContextTypes.DEFAULT_TYPE, session=None, **kwargs):
    """
    Starts the item addition wizard.
    Callback data: item_add_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    context.user_data['active_project_id'] = project_id
    
    from database.crud import get_project_categories
    from bot.keyboards.project import get_categories_selection_keyboard, get_project_management_keyboard
    
    categories = await get_project_categories(session, project_id)
    
    if not categories:
        await query.edit_message_text(
            "❌ У проекті ще немає категорій. Спочатку додай хоча б одну категорію через меню керування.",
            reply_markup=get_project_management_keyboard(project_id)
        )
        return ConversationHandler.END
        
    await query.edit_message_text(
        "📦 **Додавання нового предмету**\n\nОбери категорію:",
        parse_mode="Markdown",
        reply_markup=get_categories_selection_keyboard(project_id, categories)
    )
    return CAT_SELECT

async def handle_item_cat_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Saves the selected category and asks for item name."""
    query = update.callback_query
    await query.answer()
    
    parts = query.data.split("_")
    category_id = int(parts[-1])
    context.user_data['item_category_id'] = category_id
    
    await query.edit_message_text(
        "📝 Введи назву предмету (наприклад: *М'ясо (шия)* або *Вугілля 5кг*):",
        parse_mode="Markdown"
    )
    return ITEM_NAME

async def handle_item_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Saves item name and asks for details."""
    name = update.message.text
    context.user_data['item_name'] = name
    
    await update.message.reply_text(
        f"Предмет: **{name}** ✅\n\n"
        "Тепер введи деталі у форматі: `кількість ціна` (наприклад: `3 450` або `5 0`).\n"
        "Ціна — це орієнтовна вартість. Якщо ціна або кількість не потрібні, введи `0 0`.",
        parse_mode="Markdown"
    )
    return ITEM_DETAILS

async def handle_item_details(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Saves details and asks for verification type."""
    text = update.message.text
    try:
        qty, cost = map(float, text.split())
        context.user_data['item_qty'] = qty
        context.user_data['item_cost'] = cost
    except ValueError:
        await update.message.reply_text("❌ Неправильний формат. Введи два числа через пробіл (напр. `3 450`).")
        return ITEM_DETAILS
        
    from bot.keyboards.project import get_verification_keyboard
    
    await update.message.reply_text(
        "🧐 **Верифікація**\n\nХто повинен підтвердити виконання цього завдання?",
        parse_mode="Markdown",
        reply_markup=get_verification_keyboard()
    )
    return VERIFY_SELECT

@db_session
async def handle_item_verification(update: Update, context: ContextTypes.DEFAULT_TYPE, session=None, **kwargs):
    """Finalizes item creation."""
    query = update.callback_query
    await query.answer()
    
    verify_type = query.data.replace("verify_", "")
    project_id = context.user_data['active_project_id']
    
    from database.crud import create_item
    from bot.keyboards.project import get_project_management_keyboard
    
    # Create item in DB
    await create_item(
        session,
        category_id=context.user_data['item_category_id'],
        name=context.user_data['item_name'],
        quantity_total=context.user_data['item_qty'],
        estimated_cost=context.user_data['item_cost'],
        # verification logic to be enhanced in models/crud later
    )
    
    await query.edit_message_text(
        f"✅ Предмет **{context.user_data['item_name']}** успішно додано до проекту!",
        parse_mode="Markdown",
        reply_markup=get_project_management_keyboard(project_id)
    )
    
    context.user_data.clear()
    return ConversationHandler.END

# Define the ConversationHandler
add_item_handler = ConversationHandler(
    entry_points=[CallbackQueryHandler(start_add_item, pattern="^item_add_")],
    states={
        CAT_SELECT: [CallbackQueryHandler(handle_item_cat_selection, pattern="^item_cat_select_")],
        ITEM_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_item_name)],
        ITEM_DETAILS: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_item_details)],
        VERIFY_SELECT: [CallbackQueryHandler(handle_item_verification, pattern="^verify_")],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
    per_message=False # Use per_chat for easier debugging
)

# Define the ConversationHandler (existing)
new_project_handler = ConversationHandler(
    entry_points=[CommandHandler("new", start_new_project)],
    states={
        TITLE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_title)],
        DESCRIPTION: [MessageHandler(filters.TEXT | filters.COMMAND, get_description)],
        DATE: [MessageHandler(filters.TEXT | filters.COMMAND, get_date_and_finish)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
)
