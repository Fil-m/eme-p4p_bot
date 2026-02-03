"""
Middleware and decorators for bot handlers.
"""

import functools
import logging
from typing import Callable, Any

from telegram import Update
from telegram.ext import ContextTypes

from database.database import get_session
from database.crud import get_or_create_user

logger = logging.getLogger(__name__)

def db_session(func: Callable):
    """
    Decorator that provides a database session and the registered user to the handler.
    
    The handler should accept 'session' and 'user' as keyword arguments.
    """
    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        if not update.effective_user:
            return await func(update, context, *args, **kwargs)
            
        async with get_session() as session:
            # Automatic user registration/retrieval
            user = await get_or_create_user(
                session,
                telegram_id=update.effective_user.id,
                first_name=update.effective_user.first_name,
                username=update.effective_user.username,
                last_name=update.effective_user.last_name,
                language_code=update.effective_user.language_code or "uk"
            )
            
            # Pass session and user to the handler
            kwargs['session'] = session
            kwargs['user'] = user
            
            try:
                return await func(update, context, *args, **kwargs)
            except Exception as e:
                logger.error(f"Error in handler {func.__name__}: {e}", exc_info=True)
                if update.message:
                    await update.message.reply_text("Вибачте, сталася помилка при обробці вашого запиту. 😔")
                elif update.callback_query:
                    await update.callback_query.message.reply_text("Вибачте, сталася помилка. 😔")
                raise
                
    return wrapper
