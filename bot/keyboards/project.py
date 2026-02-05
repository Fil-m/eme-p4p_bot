"""
Inline keyboards for project management.
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from database.models import Project

def get_projects_list_keyboard(projects: list[Project], show_explore: bool = True) -> InlineKeyboardMarkup:
    """
    Creates a keyboard with a list of projects.
    """
    buttons = []
    for project in projects:
        buttons.append([InlineKeyboardButton(text=f"📂 {project.title}", callback_data=f"proj_view_{project.id}")])
    
    # Add a button to create a new project
    buttons.append([InlineKeyboardButton(text="➕ Створити новий проект", callback_data="proj_new")])
    
    if show_explore:
        buttons.append([InlineKeyboardButton(text="🌐 Всі проекти", callback_data="proj_discover")])
    
    return InlineKeyboardMarkup(buttons)

def get_project_dashboard_keyboard(project_id: int, is_creator: bool = False, basket_count: int = 0, is_participant: bool = True) -> InlineKeyboardMarkup:
    """
    Main project dashboard keyboard.
    If is_participant is False, shows a limited view with a Join button.
    """
    if not is_participant:
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("📋 Переглянути предмети", callback_data=f"proj_items_{project_id}")],
            [InlineKeyboardButton("🤝 ПРИЄДНАТИСЬ", callback_data=f"proj_join_{project_id}")],
            [InlineKeyboardButton("ℹ️ Інформація", callback_data=f"proj_info_{project_id}")],
            [InlineKeyboardButton("🔙 До списку", callback_data="proj_list")]
        ])

    keyboard = [
        # Row 1: Main actions
        [
            InlineKeyboardButton("📋 Переглянути все", callback_data=f"proj_items_{project_id}"),
            InlineKeyboardButton(f"🛒 Мій кошик ({basket_count})", callback_data=f"proj_basket_{project_id}")
        ],
        # Row 2: User data
        [
            InlineKeyboardButton("💰 Мої внески", callback_data=f"proj_claims_{project_id}"),
            InlineKeyboardButton("💸 Зробити внесок", callback_data=f"contrib_add_{project_id}")
        ],
        [
            InlineKeyboardButton("📊 Статистика", callback_data=f"proj_stats_{project_id}")
        ]
    ]
    
    # Row 3: Management
    manage_row = []
    if is_creator:
        manage_row.append(InlineKeyboardButton("⚙️ Керування", callback_data=f"proj_manage_{project_id}"))
    
    manage_row.append(InlineKeyboardButton("✏️ Редагувати", callback_data=f"proj_edit_{project_id}"))
    if is_creator:
        keyboard.append(manage_row)
    
    keyboard.extend([
        # Row 4: Extra
        [
            InlineKeyboardButton("📤 Поділитись", callback_data=f"proj_share_{project_id}")
        ],
        # Row 5: Navigation
        [
            InlineKeyboardButton("❌ Закрити", callback_data="proj_close"),
            InlineKeyboardButton("ℹ️ Інфо", callback_data=f"proj_info_{project_id}")
        ]
    ])
    
    return InlineKeyboardMarkup(keyboard)

def get_project_management_keyboard(project_id: int) -> InlineKeyboardMarkup:
    """
    Management menu for organizers/creator.
    """
    keyboard = [
        [InlineKeyboardButton("➕ Додати предмет", callback_data=f"item_add_{project_id}")],
        [InlineKeyboardButton("📁 Нова категорія", callback_data=f"cat_add_{project_id}")],
        [InlineKeyboardButton("🗑️ Видалити елемент", callback_data=f"item_del_list_{project_id}")],

        [InlineKeyboardButton("⛔ ВИДАЛИТИ ПРОЕКТ ⛔", callback_data=f"proj_delete_ask_{project_id}")],
        [InlineKeyboardButton("🔙 Назад до проекту", callback_data=f"proj_view_{project_id}")]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_standard_categories_keyboard(project_id: int) -> InlineKeyboardMarkup:
    """
    Keyboard with standard category templates.
    """
    from database.models import CategoryType
    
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
    
    keyboard = []
    # Two columns
    for i in range(0, len(standards), 2):
        row = [InlineKeyboardButton(standards[i][0], callback_data=f"cat_std_{project_id}_{i}")]
        if i + 1 < len(standards):
            row.append(InlineKeyboardButton(standards[i+1][0], callback_data=f"cat_std_{project_id}_{i+1}"))
        keyboard.append(row)
        
    keyboard.append([InlineKeyboardButton("✍️ Своя категорія", callback_data=f"cat_custom_{project_id}")])
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data=f"proj_manage_{project_id}")])
    
    return InlineKeyboardMarkup(keyboard)

def get_categories_selection_keyboard(project_id: int, categories: list) -> InlineKeyboardMarkup:
    """
    Keyboard for selecting a category when adding an item.
    """
    keyboard = []
    for cat in categories:
        keyboard.append([InlineKeyboardButton(f"{cat.icon} {cat.name}", callback_data=f"item_cat_select_{project_id}_{cat.id}")])
    
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data=f"proj_manage_{project_id}")])
    return InlineKeyboardMarkup(keyboard)

def get_verification_keyboard() -> InlineKeyboardMarkup:
    """
    Keyboard for selecting verification type.
    """
    keyboard = [
        [InlineKeyboardButton("✅ Сам виконавець", callback_data="verify_self")],
        [InlineKeyboardButton("👤 Певна особа (перевіряючий)", callback_data="verify_verifier")],
        [InlineKeyboardButton("👥 Кілька свідків (1-3)", callback_data="verify_witnesses")],
        [InlineKeyboardButton("⭐ Тільки організатор", callback_data="verify_organizer")]
    ]
    return InlineKeyboardMarkup(keyboard)
def get_item_selection_keyboard(project_id: int, item_id: int) -> InlineKeyboardMarkup:
    """
    Keyboard for a single item view to add it to basket.
    """
    keyboard = [
        [InlineKeyboardButton("🛒 Додати в кошик", callback_data=f"basket_add_{project_id}_{item_id}")],
        [InlineKeyboardButton("🔙 Назад до списку", callback_data=f"proj_items_{project_id}")]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_basket_keyboard(project_id: int, basket_items: list) -> InlineKeyboardMarkup:
    """
    Keyboard for the user's basket.
    """
    keyboard = []
    
    if basket_items:
        keyboard.append([InlineKeyboardButton("✅ Підтвердити все", callback_data=f"basket_confirm_{project_id}")])
        keyboard.append([InlineKeyboardButton("🗑️ Очистити кошик", callback_data=f"basket_clear_{project_id}")])
    
    keyboard.append([InlineKeyboardButton("🔙 Назад до дашборду", callback_data=f"proj_view_{project_id}")])
    return InlineKeyboardMarkup(keyboard)

def get_claims_list_keyboard(project_id: int, claims: list) -> InlineKeyboardMarkup:
    """
    Keyboard for managing the user's own claims.
    """
    keyboard = []
    
    for claim in claims:
        # Use simple string checks for draft/mock behavior if enums are acting up, 
        # but here we use claim.status.value assuming it's PENDING or COMPLETED
        status_icon = "⚪" if claim.status.value == "pending" else "✅"
        
        if claim.status.value == "pending":
            keyboard.append([InlineKeyboardButton(f"✅ Виконати: {claim.item.name}", callback_data=f"claim_done_{project_id}_{claim.id}")])
        else:
            keyboard.append([InlineKeyboardButton(f"ℹ️ {claim.item.name} (Готово)", callback_data=f"claim_info_{project_id}_{claim.id}")])
    
    keyboard.append([InlineKeyboardButton("🔙 Назад до дашборду", callback_data=f"proj_view_{project_id}")])
    return InlineKeyboardMarkup(keyboard)


def get_delete_list_keyboard(project_id: int, project_items: list) -> InlineKeyboardMarkup:
    """
    Keyboard for selecting items to delete.
    """
    keyboard = []
    
    # Group items by category for clearer display, but here we just list them
    # For a better UX, similar to view_project_items loop would be better, 
    # but let's stick to a simple list for deletion selection first or use the same structure
    
    for item in project_items:
        keyboard.append([InlineKeyboardButton(f"🗑️ {item.name}", callback_data=f"item_del_{project_id}_{item.id}")])
        
    keyboard.append([InlineKeyboardButton("🔙 Назад до керування", callback_data=f"proj_manage_{project_id}")])
    
    return InlineKeyboardMarkup(keyboard)
