"""
Handlers for project creation and management.
"""

import logging
from datetime import datetime
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, MessageHandler, filters, CallbackQueryHandler

from bot.middleware.db import db_session
from bot.utils.helpers import generate_invite_code
from bot.utils.permissions import require_project_creator
from database.models import User, Project, VerificationType
from database.crud import create_project

logger = logging.getLogger(__name__)

# Conversation states
# Project Creation
TITLE, DESCRIPTION, DATE = range(3)
# Item Addition
CAT_SELECT, ITEM_NAME, ITEM_DETAILS, VERIFY_SELECT = range(3, 7)
# Financial Contribution
CONTRIB_AMOUNT = 8
# Project Editing
EDIT_TITLE, EDIT_DESC, EDIT_DATE = range(10, 13)
# Category Addition
CAT_NAME = 20

@db_session
async def start_new_project(update: Update, context: ContextTypes.DEFAULT_TYPE, user: User, **kwargs):
    """Starts the project creation wizard."""
    message = update.effective_message
    if update.callback_query:
        await update.callback_query.answer()
    
    await message.reply_text(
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
    await session.commit()
    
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
async def projects_list_callback(update: Update, context: ContextTypes.DEFAULT_TYPE, user: User, session=None, **kwargs):
    """Callback version of projects_list - returns to projects menu."""
    query = update.callback_query
    await query.answer()
    
    # Reuse the logic but edit message instead of new one
    from database.crud import get_user_projects
    from bot.keyboards.project import get_projects_list_keyboard
    
    projects = await get_user_projects(session, user.id)
    
    text = "📂 **Мої проекти:**\n\nОбери проект для перегляду та керування:"
    if not projects:
        text = "📂 **Мої проекти:**\n\nУ тебе ще немає створених проектів. 🕸️"

    await query.edit_message_text(
        text, 
        parse_mode="Markdown",
        reply_markup=get_projects_list_keyboard(projects)
    )

@db_session
async def projects_list(update: Update, context: ContextTypes.DEFAULT_TYPE, user: User, session=None, **kwargs):
    """Shows the list of user's projects with inline buttons."""
    from database.crud import get_user_projects
    from bot.keyboards.project import get_projects_list_keyboard
    
    projects = await get_user_projects(session, user.id)
    
    if not projects:
        # Fix: Show buttons even if no projects
        from bot.keyboards.project import get_projects_list_keyboard
        
        await update.message.reply_text(
            "📂 **Мої проекти:**\n\nУ тебе ще немає створених проектів. 🕸️\n\n"
            "Використовуй /new, щоб створити свій перший проект!",
            parse_mode="Markdown",
            reply_markup=get_projects_list_keyboard([])
        )
        return

    from bot.utils.helpers import escape_markdown
    text = "📂 **Мої проекти:**\n\nОбери проект для перегляду та керування:"
    
    # Simple list as message, with buttons in keyboard
    # Labels in buttons don't need markdown escaping usually, but let's be safe with title usage elsewhere
    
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
    
    from database.crud import get_project_by_id, is_user_participant
    from bot.keyboards.project import get_project_dashboard_keyboard
    from bot.utils.helpers import format_datetime
    
    project = await get_project_by_id(session, project_id)
    
    if not project:
        await query.edit_message_text("❌ Проект не знайдено.")
        return

    from bot.utils.helpers import escape_markdown
    
    from database.crud import get_project_financial_stats, get_project_claims, get_user_basket
    from database.models import ClaimStatus
    
    stats = await get_project_financial_stats(session, project_id)
    basket_items = await get_user_basket(session, user.id)
    basket_count = len(basket_items)
    
    is_creator = project.creator_id == user.id
    total_items_count = sum(len(c.items) for c in project.categories)
    verified_claims = await get_project_claims(session, project_id, status=ClaimStatus.VERIFIED)
    
    progress = 0
    if total_items_count > 0:
        progress = int((len(verified_claims) / total_items_count) * 100)
    
    from bot.utils.helpers import format_money, escape_markdown
    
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
    
    # Check if user is participant
    is_participant = await is_user_participant(session, project_id, user.id)
    
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=get_project_dashboard_keyboard(project_id, is_creator, basket_count, is_participant=is_participant)
    )

@db_session
async def discover_projects_list(update: Update, context: ContextTypes.DEFAULT_TYPE, user: User, session=None, **kwargs):
    """Shows the list of all active projects for discovery."""
    if update.callback_query:
        await update.callback_query.answer()
        message = update.effective_message
    else:
        message = update.message
        
    from database.crud import get_all_projects
    from bot.keyboards.project import get_projects_list_keyboard
    
    projects = await get_all_projects(session)
    
    if not projects:
        text = "🌐 **Всі проекти**\n\nНаразі немає жодного активного проекту. Стань першим — створи свій! 🚀"
        if update.callback_query:
            await update.callback_query.edit_message_reply_markup(reply_markup=get_projects_list_keyboard([], show_explore=False))
            await update.callback_query.edit_message_text(text, parse_mode="Markdown")
        else:
            await message.reply_text(text, parse_mode="Markdown", reply_markup=get_projects_list_keyboard([], show_explore=False))
        return

    text = "🌐 **Всі проекти:**\n\nОбери проект, щоб переглянути деталі та приєднатися:"
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="Markdown", reply_markup=get_projects_list_keyboard(projects, show_explore=False))
    else:
        await message.reply_text(text, parse_mode="Markdown", reply_markup=get_projects_list_keyboard(projects, show_explore=False))

@db_session
async def join_project_action(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """Adds user as a participant to the project."""
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    
    from database.crud import add_project_participant
    
    await add_project_participant(session, project_id, user.id)
    await session.commit()
    
    await query.answer("✅ Ви приєдналися до проекту!", show_alert=True)
    
    # Refresh dashboard
    await view_project_dashboard(update, context, user=user, session=session, **kwargs)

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
    await session.commit()
    
    await query.edit_message_text(
        f"✅ Категорію **{name}** успішно додано!",
        parse_mode="Markdown",
        reply_markup=get_project_management_keyboard(project_id)
    )

@db_session
@require_project_creator
async def start_add_custom_category(update: Update, context: ContextTypes.DEFAULT_TYPE, **kwargs):
    """Starts the custom category name prompt."""
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    context.user_data['active_project_id'] = project_id
    
    if update.effective_chat.type != "private":
        bot_username = context.bot.username
        keyboard = [[InlineKeyboardButton("📩 Перейти в особисті", url=f"https://t.me/{bot_username}?start=cat_custom_{project_id}")]]
        await query.edit_message_text(
            "⚠️ Створення нової категорії можливе лише в особистих повідомленнях боту.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return ConversationHandler.END

    await query.edit_message_text(
        "✍️ **Своя категорія**\n\nВведи назву для нової категорії (напряклад: *Оренда будиночку* або *Подарунки*):",
        parse_mode="Markdown"
    )
    return CAT_NAME

@db_session
async def handle_custom_category_name(update: Update, context: ContextTypes.DEFAULT_TYPE, session=None, **kwargs):
    """Saves the custom category."""
    name = update.message.text
    project_id = context.user_data.get('active_project_id')
    
    if not project_id:
        await update.message.reply_text("❌ Помилка: Проект не знайдено. Почни знову з /projects.")
        return ConversationHandler.END
        
    from database.models import CategoryType
    from database.crud import create_category
    from bot.keyboards.project import get_project_management_keyboard
    
    # Create category in DB (icon is generic for custom)
    await create_category(
        session,
        project_id=project_id,
        name=name,
        category_type=CategoryType.CUSTOM,
        icon="📁",
        is_custom=True
    )
    await session.commit()
    
    await update.message.reply_text(
        f"✅ Власну категорію **{name}** успішно додано!",
        parse_mode="Markdown",
        reply_markup=get_project_management_keyboard(project_id)
    )
    
    return ConversationHandler.END

add_category_handler = ConversationHandler(
    entry_points=[CallbackQueryHandler(start_add_custom_category, pattern="^cat_custom_")],
    states={
        CAT_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_custom_category_name)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
)

@db_session
async def view_project_items(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, project_id=None, **kwargs):
    """
    Shows all items in the project grouped by categories.
    Callback data: proj_items_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    if project_id is None:
        project_id = int(query.data.split("_")[-1])
    
    from database.crud import get_project_by_id, get_category_items, get_user_basket, get_item_claims
    from bot.utils.helpers import format_quantity, format_money
    from bot.keyboards.project import get_project_dashboard_keyboard
    from database.models import ClaimStatus
    
    project = await get_project_by_id(session, project_id)
    
    if not project:
        await query.edit_message_text("❌ Проект не знайдено.")
        return

    # Load current basket to show indicators
    basket_items = await get_user_basket(session, user.id)
    basket_item_ids = {bi.item_id for bi in basket_items}

    if not project.categories:
        await query.edit_message_text(
            "📦 **Предмети проекту**\n\nУ цьому проекті ще немає жодного предмету чи завдання.",
            reply_markup=get_project_dashboard_keyboard(project_id, project.creator_id == user.id)
        )
        return

    text = f"📦 **Предмети проекту: {project.title}**\n\n_Натисни на предмет, щоб взяти його або підтвердити виконання іншим._\n\n"
    keyboard = []
    
    for category in project.categories:
        items = await get_category_items(session, category.id)
        
        text += f"{category.icon} **{category.name}**\n"
        if not items:
            text += "  _Поки що порожньо_\n"
        else:
            for item in items:
                # Check claims for this item
                claims = await get_item_claims(session, item.id)
                
                status_icon = "⚪"
                is_claimable = True
                
                if item.id in basket_item_ids:
                    status_icon = "🛒"
                elif not claims:
                    status_icon = "⚪"
                else:
                    # Determine status based on claims
                    any_unverified = any(c.status == ClaimStatus.COMPLETED for c in claims)
                    all_verified = all(c.status == ClaimStatus.VERIFIED for c in claims)
                    
                    if all_verified:
                        status_icon = "✅"
                        is_claimable = False
                    elif any_unverified:
                        status_icon = "⚖️" # Needs verification
                        is_claimable = False
                    else:
                        status_icon = "⏳" # Claimed but not done
                        is_claimable = False
                
                qty_str = format_quantity(item.quantity_total, item.quantity_unit) if item.quantity_total > 0 else ""
                
                # Each item becomes a row in keyboard
                item_label = f"{status_icon} {item.name}"
                if qty_str:
                    item_label += f" ({qty_str})"
                
                if is_claimable:
                    keyboard.append([InlineKeyboardButton(item_label, callback_data=f"basket_add_{project_id}_{item.id}")])
                elif status_icon == "⚖️":
                    # Show verify button if there are completed but unverified claims
                    comp_claim = next(c for c in claims if c.status == ClaimStatus.COMPLETED)
                    # Don't show verify button to the owner of the claim
                    if comp_claim.user_id != user.id:
                        verify_text = f"✅ Підтвердити: {item.name} ({comp_claim.user.first_name})"
                        keyboard.append([InlineKeyboardButton(verify_text, callback_data=f"claim_verify_{project_id}_{comp_claim.id}")])
                    else:
                        # Owner sees it's waiting for verification
                        keyboard.append([InlineKeyboardButton(f"⏳ {item.name} (Очікує підтвердження)", callback_data=f"claim_info_{project_id}_{comp_claim.id}")])
                elif status_icon == "⏳":
                    # It's claimed (PENDING). Check if current user is the owner of a pending claim
                    user_claim = next((c for c in claims if c.user_id == user.id and c.status == ClaimStatus.PENDING), None)
                    if user_claim:
                        # Allow owner to manage (mark done)
                        keyboard.append([InlineKeyboardButton(f"👉 {item.name} (Натисни для дій)", callback_data=f"claim_info_{project_id}_{user_claim.id}")])
                    else:
                        # Just show status for others
                        keyboard.append([InlineKeyboardButton(item_label, callback_data="none")])
                else:
                    keyboard.append([InlineKeyboardButton(item_label, callback_data="none")])
                
        text += "\n"

    # Navigation buttons
    keyboard.append([InlineKeyboardButton("➕ Додати свій предмет", callback_data=f"item_add_{project_id}")])
    keyboard.append([InlineKeyboardButton("🛒 Перейти до кошика", callback_data=f"proj_basket_{project_id}")])
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data=f"proj_view_{project_id}")])
    
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

@db_session
async def view_basket(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, project_id=None, **kwargs):
    """
    Shows items in the user's basket for a project.
    Callback data: proj_basket_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    if project_id is None:
        project_id = int(query.data.split("_")[-1])
    
    from database.crud import get_user_basket
    from bot.keyboards.project import get_basket_keyboard
    from bot.utils.helpers import format_quantity, format_money
    
    basket_items = await get_user_basket(session, user.id)
    # Filter for current project if needed (currently global basket, needs schema check)
    # Project ID is in project_id
    
    if not basket_items:
        await query.edit_message_text(
            "🛒 **Твій кошик порожній**\n\nОбери предмети у списку проекту, щоб додати їх сюди.",
            parse_mode="Markdown",
            reply_markup=get_basket_keyboard(project_id, [])
        )
        return

    text = "🛒 **Твій кошик:**\n\n"
    total_cost = 0
    for bi in basket_items:
        cost = float(bi.estimated_cost)
        total_cost += cost
        qty_str = format_quantity(bi.quantity, bi.item.quantity_unit)
        text += f"• **{bi.item.name}** ({qty_str}) — {format_money(cost)}\n"
    
    text += f"\n💰 Разом: **{format_money(total_cost)}**"
    
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=get_basket_keyboard(project_id, basket_items)
    )

@db_session
async def add_to_basket_action(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Adds a specific item to basket.
    Callback data: basket_add_{project_id}_{item_id}
    """
    query = update.callback_query
    await query.answer()
    
    parts = query.data.split("_")
    project_id = int(parts[2])
    item_id = int(parts[3])
    
    from database.crud import add_to_basket, get_item_by_id
    from database.models import ClaimType
    
    item = await get_item_by_id(session, item_id)
    if not item:
        await query.answer("❌ Предмет не знайдено", show_alert=True)
        return
        
    # Default to buying the full quantity for now
    await add_to_basket(
        session,
        user_id=user.id,
        item_id=item_id,
        quantity=item.quantity_total,
        claim_type=ClaimType.WILL_BUY,
        estimated_cost=item.estimated_cost
    )
    await session.commit()  # Commit changes before re-querying
    
    await query.answer("✅ Додано в кошик!", show_alert=True)
    # Refresh items view
    await view_project_items(update, context, user=user, session=session, project_id=project_id, **kwargs)

@db_session
async def clear_basket_action(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Clears the user's basket.
    Callback data: basket_clear_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    
    from database.crud import clear_user_basket
    await clear_user_basket(session, user.id)
    await session.commit()  # Commit changes before re-querying
    
    await query.answer("🧹 Кошик очищено", show_alert=True)
    await view_basket(update, context, user=user, session=session, project_id=project_id, **kwargs)
@db_session
async def basket_confirm_action(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Confirms all items in the basket and creates claims.
    Callback data: basket_confirm_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    
    from database.crud import get_user_basket, create_claim_from_basket_item, clear_user_basket
    from bot.keyboards.project import get_project_dashboard_keyboard
    
    basket_items = await get_user_basket(session, user.id)
    if not basket_items:
        await query.answer("❌ Твій кошик порожній", show_alert=True)
        return
        
    # Convert each basket item to a claim
    for bi in basket_items:
        await create_claim_from_basket_item(session, bi)
        
    # Clear the basket
    await clear_user_basket(session, user.id)
    await session.commit()  # Commit claims and basket clearing
    
    await query.edit_message_text(
        "🎉 **Вітаємо!**\n\nТвій внесок підтверджено. Ти взяв на себе зобов'язання виконати ці пункти.\n"
        "Тепер ти можеш побачити їх у розділі 'Мої внески'.",
        parse_mode="Markdown",
        reply_markup=get_project_dashboard_keyboard(project_id, is_creator=False) # Roles logic to be added
    )

@db_session
async def view_user_claims(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, project_id=None, **kwargs):
    """
    Shows all claims the user has for a project.
    Callback data: proj_claims_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    if project_id is None:
        project_id = int(query.data.split("_")[-1])
    
    from database.crud import get_user_claims
    from bot.keyboards.project import get_claims_list_keyboard
    from bot.utils.helpers import format_quantity
    
    claims = await get_user_claims(session, user.id, project_id=project_id)
    
    if not claims:
        await query.edit_message_text(
            "📋 **Твої внески**\n\nТи ще не взяв на себе жодного завдання у цьому проекті.",
            parse_mode="Markdown",
            reply_markup=get_claims_list_keyboard(project_id, [])
        )
        return

    text = "📋 **Твої внески у проект:**\n\n"
    for claim in claims:
        status_icon = "⚪" if claim.status.value == "pending" else "✅"
        qty_str = format_quantity(claim.quantity, claim.item.quantity_unit)
        text += f"{status_icon} **{claim.item.name}** ({qty_str})\n"
        if claim.status.value == "pending":
            text += "   _Статус: Очікує виконання_\n"
        else:
            text += f"   _Статус: Виконано {claim.completed_at.strftime('%d.%m %H:%M') if claim.completed_at else ''}_\n"
    
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=get_claims_list_keyboard(project_id, claims)
    )

@db_session
async def claim_done_action(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Marks a claim as completed.
    Callback data: claim_done_{project_id}_{claim_id}
    """
    query = update.callback_query
    await query.answer()
    
    parts = query.data.split("_")
    project_id = int(parts[2])
    claim_id = int(parts[3])
    
    from database.crud import update_claim_status, get_claim_by_id
    from database.models import ClaimStatus, ItemStatus
    
    claim = await update_claim_status(session, claim_id, ClaimStatus.COMPLETED)
    if claim:
        # If verification type is SELF, we can verify immediately
        if claim.item.verification_type == "verify_self":
            await update_claim_status(session, claim_id, ClaimStatus.VERIFIED)
            await query.answer("✅ Завдання виконано та підтверджено!", show_alert=True)
        else:
            await query.answer("✅ Завдання відмічено як виконане! Тепер потрібне підтвердження свідків.", show_alert=True)
    
    await view_user_claims(update, context, user=user, session=session, project_id=project_id, **kwargs)

@db_session
async def view_claim_info(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Shows details of a claim.
    Callback data: claim_info_{project_id}_{claim_id}
    """
    query = update.callback_query
    await query.answer()
    
    parts = query.data.split("_")
    project_id = int(parts[2])
    claim_id = int(parts[3])
    
    from database.crud import get_claim_by_id
    from bot.keyboards.project import get_verification_keyboard # Reusing or just back button
    
    claim = await get_claim_by_id(session, claim_id)
    
    if not claim:
        await query.answer("❌ Завдання не знайдено", show_alert=True)
        return

    from bot.utils.helpers import format_quantity, format_datetime
    from database.models import ClaimStatus
    
    status_emoji = "✅" # It's completed/verified if we are here usually
    
    text = (
        f"ℹ️ **Деталі внеску**\n\n"
        f"📦 Предмет: **{claim.item.name}**\n"
        f"🔢 Кількість: {format_quantity(claim.quantity, claim.item.quantity_unit)}\n"
        f"👤 Виконавець: {claim.user.first_name}\n"
        f"🕒 Дата виконання: {format_datetime(claim.completed_at) if claim.completed_at else 'Н/Д'}\n"
        f"📝 Нотатка: {claim.note if claim.note else '—'}\n"
    )
    
    if claim.verification_confirmations:
        text += f"\n👥 **Підтвердження ({len(claim.verification_confirmations)}):**\n"
        # We could list witnesses here if needed
        
    keyboard = []
    
    # Contextual Actions
    # 1. If PENDING and user is owner -> Mark Done
    if claim.status == ClaimStatus.PENDING and claim.user_id == user.id:
        keyboard.append([InlineKeyboardButton("✅ Позначити виконаним", callback_data=f"claim_done_{project_id}_{claim.id}")])
        
    # 2. If COMPLETED and user is NOT owner -> Verify (Witness/Organizer)
    # TODO: Add specific witness logic if needed, but for now allow participants to verify
    if claim.status == ClaimStatus.COMPLETED and claim.user_id != user.id:
        keyboard.append([InlineKeyboardButton("✅ Підтвердити виконання", callback_data=f"claim_verify_{project_id}_{claim.id}")])
        
    keyboard.append([InlineKeyboardButton("🔙 Назад до списку", callback_data=f"proj_items_{project_id}")])
    
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


@db_session
async def verify_claim_action(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Adds a witness confirmation to a claim.
    Callback data: claim_verify_{project_id}_{claim_id}
    """
    query = update.callback_query
    await query.answer()
    
    parts = query.data.split("_")
    project_id = int(parts[2])
    claim_id = int(parts[3])
    
    from database.crud import get_claim_by_id, add_verification_confirmation, update_claim_status
    from database.models import ClaimStatus
    
    claim = await get_claim_by_id(session, claim_id)
    if not claim or claim.user_id == user.id:
        await query.answer("❌ Ти не можеш підтверджувати власні завдання!", show_alert=True)
        return
        
    if claim.status == ClaimStatus.VERIFIED:
        await query.answer("✅ Це завдання вже підтверджено", show_alert=True)
        return

    # Add verification record
    try:
        await add_verification_confirmation(session, claim_id, user.id)
    except Exception: # Likely already confirmed
        await query.answer("⚠️ Ти вже підтвердив це завдання", show_alert=True)
        return
        
    # Re-fetch with confirmations
    # Force refresh to get new confirmation count from DB/session
    # Since we added via ID, backref might not have fired if object was loaded
    await session.refresh(claim, attribute_names=['verification_confirmations'])
    
    # Check if we have enough witnesses (MVP: 1 witness for others)
    # TODO: Use item.verification_required_count
    if len(claim.verification_confirmations) >= 1:
        await update_claim_status(session, claim_id, ClaimStatus.VERIFIED)
        await query.answer("✅ Завдання тепер офіційно підтверджено!", show_alert=True)
    else:
        await query.answer("✅ Твій голос враховано! Потрібно більше свідків.", show_alert=True)
        
    await session.commit()
    await view_project_items(update, context, user=user, session=session, project_id=project_id, **kwargs)

@db_session
async def view_project_info(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Shows detailed project information and participants.
    Callback data: proj_info_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    
    from database.crud import get_project_by_id, get_project_participants
    from bot.utils.helpers import format_datetime, escape_markdown
    
    project = await get_project_by_id(session, project_id)
    participants = await get_project_participants(session, project_id)
    
    text = (
        f"ℹ️ **Інформація про проект**\n\n"
        f"📌 **{escape_markdown(project.title)}**\n"
        f"📝 {escape_markdown(project.description) if project.description else 'Опис відсутній'}\n"
        f"📅 Дата: {format_datetime(project.event_date)}\n"
        f"👤 Організатор: {escape_markdown(project.creator.first_name)}\n\n"
        f"👥 **Учасники ({len(participants)}):**\n"
    )
    
    for p in participants:
        status = "👑" if p.id == project.creator_id else "👤"
        text += f"• {status} {p.first_name}\n"
        
    keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data=f"proj_view_{project_id}")]]
    
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

@db_session
async def view_project_stats(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Shows project statistics and balance sheet.
    Callback data: proj_stats_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    
    from database.crud import get_project_financial_stats, get_project_contributions, get_project_claims
    from database.models import ClaimStatus
    from bot.utils.helpers import format_money
    
    stats = await get_project_financial_stats(session, project_id)
    contributions = await get_project_contributions(session, project_id)
    verified_claims = await get_project_claims(session, project_id, status=ClaimStatus.VERIFIED)
    
    text = (
        f"📊 **Баланс проекту**\n\n"
        f"💰 Зібрано: **{format_money(stats['total_contributions'])}**\n"
        f"💸 Витрачено (підтв.): **{format_money(stats['total_verified_purchases'])}**\n"
        f"🏦 Залишок: **{format_money(stats['total_contributions'] - stats['total_verified_purchases'])}**\n\n"
        f"🧾 **Останні внески:**\n"
    )
    
    if not contributions:
        text += "_Фінансових внесків ще не було._\n"
    else:
        for c in contributions[:5]: # Top 5
            text += f"• {c.user.first_name}: {format_money(float(c.amount))}\n"
            
    text += f"\n✅ **Підтверджені витрати/дичина:**\n"
    if not verified_claims:
        text += "_Жодна витрата ще не підтверджена._\n"
    else:
        for c in verified_claims[:5]:
            text += f"• {c.item.name}: {format_money(float(c.actual_cost))} ({c.user.first_name})\n"
            
    keyboard = [
        [InlineKeyboardButton("🔙 Назад", callback_data=f"proj_view_{project_id}")]
    ]
    
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

@db_session
async def view_project_share(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Shows sharing details.
    Callback data: proj_share_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    from database.crud import get_project_by_id
    project = await get_project_by_id(session, project_id)
    
    bot_username = context.bot.username
    invite_link = f"https://t.me/{bot_username}?start={project.invite_code}"
    
    text = (
        f"📤 **Поділитись проектом**\n\n"
        f"Відправ цей код або посилання друзям, щоб вони могли приєднатись:\n\n"
        f"🔑 Код: `{project.invite_code}`\n\n"
        f"🔗 Посилання:\n{invite_link}"
    )
    
    keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data=f"proj_view_{project_id}")]]
    
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# States for Project Editing

@db_session
async def start_edit_project(update: Update, context: ContextTypes.DEFAULT_TYPE, session=None, **kwargs):
    """Starts the project editing wizard."""
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    context.user_data['edit_project_id'] = project_id
    
    await query.edit_message_text(
        "✏️ **Редагування проекту**\n\nВведи нову назву проекту (або /skip, щоб залишити поточну):",
        parse_mode="Markdown"
    )
    return EDIT_TITLE

@db_session
async def process_edit_title(update: Update, context: ContextTypes.DEFAULT_TYPE, session=None, **kwargs):
    """Processes the new project title."""
    text = update.message.text
    if text != "/skip":
        context.user_data['new_title'] = text
        
    await update.message.reply_text("Введи новий опис проекту (або /skip):")
    return EDIT_DESC

@db_session
async def process_edit_desc(update: Update, context: ContextTypes.DEFAULT_TYPE, session=None, **kwargs):
    """Processes the new project description."""
    text = update.message.text
    if text != "/skip":
        context.user_data['new_desc'] = text
        
    await update.message.reply_text("Введи нову дату події у форматі `ДД.ММ.РРРР` (або /skip):", parse_mode="Markdown")
    return EDIT_DATE

@db_session
async def process_edit_date(update: Update, context: ContextTypes.DEFAULT_TYPE, session=None, **kwargs):
    """Processes the new project date and saves changes."""
    text = update.message.text
    project_id = context.user_data['edit_project_id']
    
    from database.crud import get_project_by_id
    project = await get_project_by_id(session, project_id)
    
    if text != "/skip":
        try:
            from datetime import datetime
            new_date = datetime.strptime(text, "%d.%m.%Y")
            project.event_date = new_date
        except ValueError:
            await update.message.reply_text("❌ Некоректний формат дати. Спробуй ще раз (`ДД.ММ.РРРР`) або /skip:")
            return EDIT_DATE
            
    if 'new_title' in context.user_data:
        project.title = context.user_data['new_title']
    if 'new_desc' in context.user_data:
        project.description = context.user_data['new_desc']
        
    await session.flush()
    
    # Cleanup
    context.user_data.pop('new_title', None)
    context.user_data.pop('new_desc', None)
    context.user_data.pop('edit_project_id', None)
    
    await update.message.reply_text("✅ Зміни збережено! Повертаюсь до дашборду...")
    
    # We can't easily trigger the dashboard callback here, so we just end
    return ConversationHandler.END

edit_project_handler = ConversationHandler(
    entry_points=[CallbackQueryHandler(start_edit_project, pattern="^proj_edit_")],
    states={
        EDIT_TITLE: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_edit_title)],
        EDIT_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_edit_desc)],
        EDIT_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_edit_date)],
    },
    fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
    per_chat=True,
    per_user=True,
    name="edit_project"
)

# States for Contribution

@db_session
async def start_add_contribution(update: Update, context: ContextTypes.DEFAULT_TYPE, session=None, **kwargs):
    """
    Starts the financial contribution wizard.
    Callback data: contrib_add_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    context.user_data['active_project_id'] = project_id
    
    if update.effective_chat.type != "private":
        bot_username = context.bot.username
        keyboard = [[InlineKeyboardButton("📩 Перейти в особисті", url=f"https://t.me/{bot_username}?start=contrib_add_{project_id}")]]
        await query.edit_message_text(
            "⚠️ Додавання внеску можливе лише в особистих повідомленнях боту.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return ConversationHandler.END

    await query.edit_message_text(
        "💰 **Додати фінансовий внесок**\n\nВведи суму грошей, яку ти хочеш передати в загальний бюджет проекту:",
        parse_mode="Markdown"
    )
    return CONTRIB_AMOUNT

@db_session
async def process_contrib_amount(update: Update, context: ContextTypes.DEFAULT_TYPE, session=None, **kwargs):
    """Processes the contribution amount."""
    try:
        amount = float(update.message.text)
        if amount <= 0: raise ValueError
    except ValueError:
        await update.message.reply_text("❌ Будь ласка, введи коректну суму (число більше 0).")
        return CONTRIB_AMOUNT
        
    project_id = context.user_data['active_project_id']
    user = kwargs.get('user')
    
    from database.crud import create_contribution
    await create_contribution(session, project_id, user.id, amount, "Прямий внесок")
    
    await update.message.reply_text(
        f"✅ Твій внесок **{amount} грн** успішно додано! Дякуємо! 🙏",
        parse_mode="Markdown"
    )
    
    # Show dashboard again (we need to trigger it manually or send new)
    # For now, just end the conversation
    return ConversationHandler.END

from telegram.ext import ConversationHandler, MessageHandler, filters

add_contrib_handler = ConversationHandler(
    entry_points=[CallbackQueryHandler(start_add_contribution, pattern="^contrib_add_")],
    states={
        CONTRIB_AMOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, process_contrib_amount)],
    },
    fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
    per_chat=True,
    per_user=True,
    name="add_contribution"
)

@db_session
@require_project_creator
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
    
    if update.effective_chat.type != "private":
        bot_username = context.bot.username
        # Deep link to start adding item
        # We can use start=add_item_{project_id} if we implement deep linking, 
        # OR just tell them to go to PM. 
        # Simple for now: Just a button to the bot.
        
        keyboard = [[InlineKeyboardButton("📩 Перейти в особисті", url=f"https://t.me/{bot_username}?start=item_add_{project_id}")]]
        await query.edit_message_text(
            "⚠️ Додавання предметів можливе лише в особистих повідомленнях боту.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return ConversationHandler.END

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
    import re
    # Robust parsing: find any two numbers (int or float) in the text
    # This allows "3 kg 450 uah", "3 450", "3.5L 100", etc.
    # Regex explanation:
    # (\d+(?:[.,]\d+)?)  -> Capture group 1: Number (integer or float with . or ,)
    # .*?                -> Non-greedy match of any text in between
    # (\d+(?:[.,]\d+)?)  -> Capture group 2: Second number
    match = re.search(r"(\d+(?:[.,]\d+)?).*?(\d+(?:[.,]\d+)?)", text)
    
    if match:
        try:
            qty_str = match.group(1).replace(',', '.')
            cost_str = match.group(2).replace(',', '.')
            
            qty = float(qty_str)
            cost = float(cost_str)
            
            context.user_data['item_qty'] = qty
            context.user_data['item_cost'] = cost
        except ValueError:
             await update.message.reply_text("❌ Помилка чисел. Спробуй ще раз (наприклад `3 450`).")
             return ITEM_DETAILS
    else:
        # Fallback to strict split if regex fails (though regex is quite broad)
        # or just try to find at least one number? 
        # For now, if strict 2 numbers aren't found, ask again.
        await update.message.reply_text("❌ Не знайдено двох чисел (кількість та ціна). Введи наприклад: `3 кг 450 грн` або `5 0`.")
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
    user = kwargs.get('user')
    
    from database.crud import create_item
    from bot.keyboards.project import get_project_management_keyboard
    
    # Create item in DB
    await create_item(
        session,
        category_id=context.user_data['item_category_id'],
        name=context.user_data['item_name'],
        quantity_total=context.user_data['item_qty'],
        estimated_cost=context.user_data['item_cost'],
        verification_type=VerificationType(verify_type) if verify_type in [v.value for v in VerificationType] else VerificationType.SELF
    )
    await session.commit()
    
    await query.answer(f"✅ Предмет {context.user_data['item_name']} успішно додано!", show_alert=True)
    
    context.user_data.clear()
    
    # Redirect to project dashboard instead of management
    # Borrowing logic from view_project_dashboard but skipping the query.answer() as we just did one
    from database.crud import get_project_by_id, get_project_financial_stats, get_user_basket, get_project_claims
    from bot.keyboards.project import get_project_dashboard_keyboard
    from bot.utils.helpers import format_datetime, format_money, escape_markdown
    from database.models import ClaimStatus
    
    project = await get_project_by_id(session, project_id)
    stats = await get_project_financial_stats(session, project_id)
    basket_items = await get_user_basket(session, user.id)
    basket_count = len(basket_items)
    
    is_creator = project.creator_id == user.id
    total_items_count = sum(len(c.items) for c in project.categories)
    verified_claims = await get_project_claims(session, project_id, status=ClaimStatus.VERIFIED)
    
    progress = 0
    if total_items_count > 0:
        progress = int((len(verified_claims) / total_items_count) * 100)
    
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
    
    await query.edit_message_text(
        text,
        parse_mode="Markdown",
        reply_markup=get_project_dashboard_keyboard(project_id, is_creator, basket_count)
    )
    
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancels and ends the conversation."""
    await update.message.reply_text(
        "❌ Дія скасована.",
        reply_markup=ReplyKeyboardRemove()
    )
    return ConversationHandler.END

# Define the ConversationHandler
async def fallback_to_manage(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles 'Back' button during item addition to exit conversation."""
    query = update.callback_query
    await query.answer()
    
    # We need to extract project_id to show the menu
    # format: proj_manage_{project_id}
    try:
        project_id = int(query.data.split("_")[-1])
        from bot.keyboards.project import get_project_management_keyboard
        
        await query.edit_message_text(
            "⚙️ **Керування проектом**\n\nОбери дію:",
            parse_mode="Markdown",
            reply_markup=get_project_management_keyboard(project_id)
        )
    except Exception:
        # Fallback if something is wrong
        await query.edit_message_text("🔙 Повернулися назад.")
        
    context.user_data.clear()
    return ConversationHandler.END

# Define the ConversationHandler
add_item_handler = ConversationHandler(
    entry_points=[CallbackQueryHandler(start_add_item, pattern="^item_add_")],
    states={
        CAT_SELECT: [
            CallbackQueryHandler(handle_item_cat_selection, pattern="^item_cat_select_"),
            CallbackQueryHandler(fallback_to_manage, pattern="^proj_manage_") # Back button trap fix
        ],
        ITEM_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_item_name)],
        ITEM_DETAILS: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_item_details)],
        VERIFY_SELECT: [CallbackQueryHandler(handle_item_verification, pattern="^verify_")],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
    per_message=False # Use per_chat for easier debugging
)

# Define the ConversationHandler (existing)
new_project_handler = ConversationHandler(
    entry_points=[
        CommandHandler("new", start_new_project),
        CallbackQueryHandler(start_new_project, pattern="^proj_new$")
    ],
    states={
        TITLE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_title)],
        DESCRIPTION: [MessageHandler(filters.TEXT | filters.COMMAND, get_description)],
        DATE: [MessageHandler(filters.TEXT | filters.COMMAND, get_date_and_finish)],
    },
    fallbacks=[CommandHandler("cancel", cancel)],
)

@db_session
async def view_project_settings(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Shows project settings.
    Callback data: proj_settings_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    
    await query.edit_message_text(
        "⚙️ **Налаштування проекту**\n\n"
        "Цей розділ наразі знаходиться у розробці. 🛠️\n\n"
        "Тут можна буде налаштувати:\n"
        "• Хто може додавати предмети\n"
        "• Чи потрібна верифікація для всіх витрат\n"
        "• Колірну схему проектів\n"
        "• Повідомлення про зміни",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🔙 Назад до проекту", callback_data=f"proj_view_{project_id}")]
        ])
    )

from bot.utils.permissions import require_project_creator

@db_session
@require_project_creator
async def view_delete_list(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, project_id=None, **kwargs):
    """
    Shows a list of items to delete.
    Callback data: item_del_list_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    if project_id is None:
        project_id = int(query.data.split("_")[-1])
    
    from database.crud import get_project_by_id, get_category_items
    from bot.keyboards.project import get_delete_list_keyboard, get_project_management_keyboard
    
    project = await get_project_by_id(session, project_id)
    # Check is redundant here due to decorator but good for type hinting
    if not project:
        await query.edit_message_text("❌ Проект не знайдено.")
        return

    # Collect all items
    all_items = []
    for category in project.categories:
        items = await get_category_items(session, category.id)
        all_items.extend(items)
        
    if not all_items:
        await query.edit_message_text(
            "🗑️ **Видалення елементів**\n\nУ цьому проекті немає елементів для видалення.",
            parse_mode="Markdown",
            reply_markup=get_project_management_keyboard(project_id)
        )
        return

    await query.edit_message_text(
        "🗑️ **Видалення елементів**\n\nНатисніть на елемент, щоб видалити його безповоротно:",
        parse_mode="Markdown",
        reply_markup=get_delete_list_keyboard(project_id, all_items)
    )

@db_session
@require_project_creator
async def item_delete_action(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Deletes an item.
    Callback data: item_del_{project_id}_{item_id}
    """
    query = update.callback_query
    await query.answer()
    
    parts = query.data.split("_")
    project_id = int(parts[2])
    item_id = int(parts[3])
    
    from database.crud import delete_item, get_item_by_id
    
    # Check item existence first to get name for message
    item = await get_item_by_id(session, item_id)
    item_name = item.name if item else "Предмет"
    
    success = await delete_item(session, item_id)
    
    if success:
        await session.commit()
        await query.answer(f"✅ {item_name} видалено!", show_alert=True)
        # Refresh the list
        await view_delete_list(update, context, user=user, session=session, project_id=project_id, **kwargs)
    else:
        await query.answer("❌ Не вдалося видалити предмет.", show_alert=True)

@db_session
@require_project_creator
async def ask_delete_project(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Confirms project deletion.
    Callback data: proj_delete_ask_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    
    keyboard = [
        [InlineKeyboardButton("✅ ТАК, ВИДАЛИТИ", callback_data=f"proj_delete_confirm_{project_id}")],
        [InlineKeyboardButton("🔙 Ні, я передумав", callback_data=f"proj_manage_{project_id}")]
    ]
    
    await query.edit_message_text(
        "⛔ **УВАГА! ВИДАЛЕННЯ ПРОЕКТУ** ⛔\n\n"
        "Ви збираєтесь видалити цей проект та ВСІ пов'язані дані (категорії, предмети, внески).\n"
        "Цю дію **неможливо** відмінити.\n\n"
        "Ви впевнені?",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

@db_session
async def confirm_delete_project(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, **kwargs):
    """
    Executes project deletion.
    Callback data: proj_delete_confirm_{project_id}
    """
    query = update.callback_query
    await query.answer()
    
    project_id = int(query.data.split("_")[-1])
    
    from database.crud import delete_project
    
    success = await delete_project(session, project_id)
    await session.commit()
    
    if success:
        await query.edit_message_text(
            "🗑️ Проект успішно видалено.",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 До списку проектів", callback_data="proj_list")]])
        )
    else:
        await query.edit_message_text(
            "❌ Помилка видалення проекту.",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 До списку проектів", callback_data="proj_list")]])
        )
