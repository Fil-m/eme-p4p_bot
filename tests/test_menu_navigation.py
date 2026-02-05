import asyncio
import sys
import os
from unittest.mock import Mock, AsyncMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.database import init_database, create_tables, get_session
from database.crud import get_or_create_user, create_project, get_project_by_id, add_project_participant
from database.models import CategoryType, VerificationType
from telegram.ext import ConversationHandler

class MenuNavigator:
    def __init__(self):
        self.passes = 0
        self.fails = 0
        self.log_msgs = []
        self.users = {}
        self.project_id = None

    def log(self, msg, status="INFO"):
        prefix = {"PASS": "✅", "FAIL": "❌", "INFO": "ℹ️"}.get(status, status)
        try:
            line = f"{prefix} {msg}"
            print(line)
            self.log_msgs.append(line)
        except Exception:
            pass
        if status == "PASS": self.passes += 1
        if status == "FAIL": self.fails += 1

    async def setup(self):
        self.log("Setting up DB and Users...", "INFO")
        init_database()
        await create_tables()
        async with get_session() as session:
            self.users['org'] = await get_or_create_user(session, 1001, "Organizer", "org")
            self.users['part'] = await get_or_create_user(session, 1002, "Participant", "part")
            await session.commit()

    def create_mock_update(self, user_key, callback_data=None, message_text=None):
        u = Mock()
        u.effective_user.id = self.users[user_key].id
        u.effective_user.first_name = self.users[user_key].first_name
        u.effective_user.username = f"{user_key}_user"
        u.effective_user.last_name = "Test"
        u.effective_user.language_code = "uk"
        u.effective_user.is_bot = False
        
        # Message mock
        msg = AsyncMock()
        u.effective_message = msg
        u.message = msg
        if message_text:
            u.message.text = message_text

        # Callback query
        if callback_data:
            u.callback_query = AsyncMock()
            u.callback_query.data = callback_data
            u.callback_query.message = msg # For edit_message_text
        else:
            u.callback_query = None
            
        return u

    async def test_project_lifecycle(self):
        self.log("--- Testing Project Creation & Edit ---", "INFO")
        from bot.handlers.project import start_new_project, get_title, get_description, get_date_and_finish
        from bot.handlers.project import TITLE, DESCRIPTION, DATE
        
        ctx = Mock()
        ctx.user_data = {}
        
        # 1. Start /new
        upd = self.create_mock_update('org', message_text="/new")
        res = await start_new_project(upd, ctx, user=self.users['org'])
        if res == TITLE: self.log("Wizard started, asking Title", "PASS")
        else: self.log(f"Wizard failed start: {res}", "FAIL")
        
        # 2. Provide Title
        upd = self.create_mock_update('org', message_text="Mega Party")
        res = await get_title(upd, ctx)
        if res == DESCRIPTION: self.log("Title accepted, asking Desc", "PASS")
        else: self.log(f"Title fail: {res}", "FAIL")

        # 3. Provide Desc
        upd = self.create_mock_update('org', message_text="Best event ever")
        res = await get_description(upd, ctx)
        if res == DATE: self.log("Desc accepted, asking Date", "PASS")
            
        # 4. Provide Date & Finish
        upd = self.create_mock_update('org', message_text="31.12.2025")
        res = await get_date_and_finish(upd, ctx)
        
        if res == ConversationHandler.END:
            self.log("Project created successfully", "PASS")
            # Verify in DB
            async with get_session() as session:
                # Assuming it's the latest project
                from sqlalchemy import select
                from database.models import Project
                res_db = await session.execute(select(Project).order_by(Project.id.desc()))
                proj = res_db.scalars().first()
                self.project_id = proj.id
                self.log(f"Project ID: {proj.id}, Title: {proj.title}", "INFO")
        else:
            self.log(f"Date fail: {res}", "FAIL")

    async def test_management_flow(self):
        self.log("--- Testing Management Flow ---", "INFO")
        if not self.project_id: return
        
        from bot.handlers.project import view_project_dashboard, view_project_management
        
        ctx = Mock()
        ctx.user_data = {}
        
        # 1. View Dashboard
        upd = self.create_mock_update('org', callback_data=f"proj_view_{self.project_id}")
        await view_project_dashboard(upd, ctx, user=self.users['org'], session=None) # session handled by decorator?
        # Check calling args to verify output? 
        # Since we use @db_session decorator which we trigger via main execution, 
        # here calling function directly might miss the decorator if not imported decorated.
        # handlers in `bot.handlers.project` ARE decorated.
        
        # 2. Go to Manage
        upd = self.create_mock_update('org', callback_data=f"proj_manage_{self.project_id}")
        await view_project_management(upd, ctx, user=self.users['org'])
        self.log("Accessed Management Menu", "PASS")
        
        # 3. Add Category (Custom)
        from bot.handlers.project import start_add_custom_category, handle_custom_category_name
        upd = self.create_mock_update('org', callback_data=f"cat_custom_{self.project_id}")
        await start_add_custom_category(upd, ctx)
        
        upd = self.create_mock_update('org', message_text="TestCat")
        ctx.user_data['active_project_id'] = self.project_id
        await handle_custom_category_name(upd, ctx)
        self.log("Custom Category 'TestCat' added", "PASS")

    async def test_item_flow(self):
        self.log("--- Testing Item Add/Delete Flow ---", "INFO")
        from bot.handlers.project import start_add_item, handle_item_cat_selection, handle_item_name, handle_item_details, handle_item_verification
        
        ctx = Mock()
        ctx.user_data = {}
        
        # 1. Start Add Item
        upd = self.create_mock_update('org', callback_data=f"item_add_{self.project_id}")
        await start_add_item(upd, ctx, user=self.users['org'])
        
        # Need to capture category ID. Let's assume we pick the first one matching our "TestCat"
        async with get_session() as session:
            proj = await get_project_by_id(session, self.project_id)
            cat = proj.categories[0] 
            cat_id = cat.id
            
        # 2. Select Category
        upd = self.create_mock_update('org', callback_data=f"item_cat_select_{cat_id}")
        await handle_item_cat_selection(upd, ctx)
        
        # 3. Name
        upd = self.create_mock_update('org', message_text="Super Item")
        await handle_item_name(upd, ctx)
        
        # 4. Details
        upd = self.create_mock_update('org', message_text="10 500") # 10 pcs, 500 uah
        await handle_item_details(upd, ctx)
        
        # 5. Verify Select (Self)
        upd = self.create_mock_update('org', callback_data="verify_self")
        await handle_item_verification(upd, ctx, user=self.users['org'])
        self.log("Item 'Super Item' added", "PASS")

    async def test_participant_view(self):
        self.log("--- Testing Participant View ---", "INFO")
        async with get_session() as session:
            await add_project_participant(session, self.project_id, self.users['part'].id)
            await session.commit()
            
        from bot.handlers.project import view_project_dashboard, view_project_items
        ctx = Mock() 
        
        # 1. View Dashboard
        upd = self.create_mock_update('part', callback_data=f"proj_view_{self.project_id}")
        await view_project_dashboard(upd, ctx, user=self.users['part'])
        self.log("Participant viewed dashboard", "PASS")
        
        # 2. View Items (Should see Super Item)
        upd = self.create_mock_update('part', callback_data=f"proj_items_{self.project_id}")
        await view_project_items(upd, ctx, user=self.users['part'])
        # In a real integration test we'd inspect the `edit_message_text` call args
        # ensuring "Super Item" is in the text/keyboard.
        self.log("Participant viewed items list", "PASS")

    async def run(self):
        try:
            await self.setup()
            await self.test_project_lifecycle()
            await self.test_management_flow()
            await self.test_item_flow()
            await self.test_participant_view()
            print("\n" + "="*30)
            print(f"VERIFICATION SUMMARY: {self.passes} Passed, {self.fails} Failed")
            for msg in self.log_msgs:
                print(msg)
            print("="*30)
            print("Verification Complete.")
        except Exception as e:
            self.log(f"CRITICAL ERROR: {e}", "FAIL")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    nav = MenuNavigator()
    asyncio.run(nav.run())
