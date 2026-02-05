import asyncio
import sys
import os
import re
from unittest.mock import Mock, AsyncMock, MagicMock

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.models import Project
from telegram import InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ConversationHandler

# Mocking the handler context since we can't easily run full bot loop here
# We will unit test the specific functions

class UXFixesTester:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        
    def log(self, msg, status="INFO"):
        prefix = {"PASS": "[PASS]", "FAIL": "[FAIL]", "ERROR": "[ERROR]", "INFO": "[INFO]"}[status]
        try:
            print(f"{prefix} {msg}")
        except UnicodeEncodeError:
            print(f"{prefix} {msg.encode('ascii', 'replace').decode()}")
        if status == "PASS": self.passed += 1
        elif status == "FAIL": self.failed += 1

    async def test_duplicate_buttons(self):
        """Test for duplicate 'Delete Item' buttons."""
        print("\n--- Testing Duplicate Buttons ---")
        try:
            from bot.keyboards.project import get_project_management_keyboard
            
            keyboard = get_project_management_keyboard(123)
            # Flatten buttons
            buttons = [btn for row in keyboard.inline_keyboard for btn in row]
            
            delete_buttons = [b for b in buttons if "Видалити елемент" in b.text]
            
            if len(delete_buttons) > 1:
                self.log(f"Found {len(delete_buttons)} delete buttons! (Expected 1)", "FAIL")
            else:
                self.log("Found unique delete button.", "PASS")
                
        except Exception as e:
            self.log(f"Error: {e}", "ERROR")

    async def test_input_parsing(self):
        """Test parsing logic extraction."""
        print("\n--- Testing Input Parsing ---")
        
        # This mirrors the logic we plan to allow
        # Regex to find two numbers (float or int) allowing for text in between
        regex = r"(\d+(?:[.,]\d+)?).*?(\d+(?:[.,]\d+)?)"
        
        test_cases = [
            ("3 450", (3.0, 450.0)),
            ("3.5 100", (3.5, 100.0)),
            ("3 kg 450", (3.0, 450.0)),
            ("3л 450 грн", (3.0, 450.0)),
            ("3.5kg for 100uah", (3.5, 100.0)),
            ("0.5 0", (0.5, 0.0)),
            ("5 pcs 200", (5.0, 200.0)), 
        ]
        
        for input_text, expected in test_cases:
            match = re.search(regex, input_text)
            if match:
                try:
                    qty = float(match.group(1).replace(',', '.'))
                    cost = float(match.group(2).replace(',', '.'))
                    if (qty, cost) == expected:
                        self.log(f"'{input_text}' -> {qty}, {cost}", "PASS")
                    else:
                        self.log(f"'{input_text}' -> {qty}, {cost} (Expected {expected})", "FAIL")
                except ValueError:
                     self.log(f"'{input_text}' -> ValueError", "FAIL")
            else:
                self.log(f"'{input_text}' -> No Match", "FAIL")

    async def run(self):
        await self.test_duplicate_buttons()
        await self.test_input_parsing()
        
        print("\n" + "="*30)
        print(f"Total: {self.passed + self.failed}, Passed: {self.passed}, Failed: {self.failed}")

if __name__ == "__main__":
    tester = UXFixesTester()
    asyncio.run(tester.run())
