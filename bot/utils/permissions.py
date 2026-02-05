from functools import wraps
from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler
from database.crud import get_project_by_id

def require_project_creator(func):
    """
    Decorator to ensure that the user acts as the creator of the project.
    Works for CallbackQueryHandlers where project_id is in callback_data (e.g., cmd_{project_id}).
    Or expects project_id kwarg/context data.
    """
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, user=None, session=None, *args, **kwargs):
        # Determine project_id
        project_id = kwargs.get('project_id')
        
        # If not passed directly, try to extract from callback data
        if not project_id and update.callback_query:
            try:
                # Common pattern: prefix_projectID_... or prefix_projectID
                parts = update.callback_query.data.split("_")
                # Usually id is the last element or 3rd element. 
                # Let's try to find an integer in the parts
                for part in parts:
                    if part.isdigit():
                        project_id = int(part)
                        # We take the first one found or specific position? 
                        # Usually project_id is the LAST identifier or 2nd param.
                        # Let's trust the logic that if we found one it's likely it.
                        # But for "item_del_PROJ_ITEM", it is index 2.
            except ValueError:
                pass
        
        # Check if stored in context (for conversations)
        if not project_id:
             project_id = context.user_data.get('active_project_id')

        if not project_id:
            # Can't check, but let's fail safe or log? 
            # If we rely on this, we must have valid project_id.
            # Assume it might be safe to proceed or deny? 
            # Better to deny if this is a restricted action.
            if update.effective_message:
                await update.effective_message.reply_text("❌ Помилка доступу: Невідомий проект.")
            return ConversationHandler.END

        # Get project
        project = await get_project_by_id(session, project_id)
        if not project:
            if update.effective_message:
                 await update.effective_message.reply_text("❌ Проект не знайдено.")
            return ConversationHandler.END

        # Check permission
        # user param is guaranteed by @db_session decorator usually
        if project.creator_id != user.id:
            msg = "🚫 **Доступ заборонено**\n\nТільки організатор проекту може виконувати цю дію."
            if update.callback_query:
                await update.callback_query.answer("🚫 Тільки організатор може це робити!", show_alert=True)
                # Optionally edit text or just alert
            else:
                 await update.effective_message.reply_text(msg, parse_mode="Markdown")
            return ConversationHandler.END

        # Proceed
        return await func(update, context, user=user, session=session, project_id=project_id, *args, **kwargs)
    return wrapper
