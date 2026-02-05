import logging
import asyncio
from telegram.ext import ExtBot
from config.settings import OWNER_ID

class TelegramLogHandler(logging.Handler):
    """
    Custom Logging Handler to send error messages to a Telegram User.
    """
    def __init__(self, bot: ExtBot):
        super().__init__()
        self.bot = bot
        self.last_error = ""
        # Filter only ERROR and above
        self.setLevel(logging.ERROR)

    def emit(self, record):
        if not OWNER_ID:
            return

        log_entry = self.format(record)
        
        # Debounce/Deduplicate simple check
        if log_entry == self.last_error:
            return
        
        self.last_error = log_entry

        # Sending message must be async, but emit is sync.
        # We need to schedule it on the loop if possible.
        try:
            loop = asyncio.get_running_loop()
            if loop.is_running():
                loop.create_task(self.send_log(log_entry))
        except RuntimeError:
            # If no loop is running, we can't send async
            pass

    async def send_log(self, message):
        try:
            # Truncate if too long for Telegram
            if len(message) > 4000:
                message = message[:1000] + "\n...\n" + message[-2900:]
            
            text = f"🚨 **BOT ERROR REPORT**\n\n```\n{message}\n```"
            await self.bot.send_message(chat_id=OWNER_ID, text=text, parse_mode="Markdown")
        except Exception as e:
            # Don't recurse if sending fails
            print(f"Failed to send log to Telegram: {e}")
