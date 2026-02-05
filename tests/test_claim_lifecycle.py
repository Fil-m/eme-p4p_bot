import asyncio
import sys
import os
from unittest.mock import Mock, AsyncMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.database import init_database, create_tables, get_session
from database.crud import get_or_create_user, create_project, create_category, create_item, add_project_participant
from database.models import CategoryType, VerificationType

class ClaimLifecycleTester:
    def __init__(self):
        self.passes = 0
        self.fails = 0
        self.log_msgs = []
        self.users = {}
        self.project_id = None
        self.item_id = None
        self.claim_id = None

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
        self.log("Setting up DB...", "INFO")
        init_database()
        await create_tables()
        async with get_session() as session:
            self.users['org'] = await get_or_create_user(session, 1001, "Organizer", "org")
            self.users['part'] = await get_or_create_user(session, 1002, "Participant", "part")
            
            import random
            rand_code = f"LIFECYCLE{random.randint(1000,9999)}"
            proj = await create_project(session, self.users['org'].id, "Lifecycle Test", rand_code)
            self.project_id = proj.id
            
            cat = await create_category(session, proj.id, "Cat", CategoryType.TASKS)
            item = await create_item(
                session, cat.id, "Task Item", 
                quantity_total=1, estimated_cost=100, 
                verification_type=VerificationType.WITNESSES
            )
            self.item_id = item.id
            
            await add_project_participant(session, proj.id, self.users['part'].id)
            await session.commit()
            
    def create_mock(self, user_key, data=None):
        u = Mock()
        u.effective_user.id = self.users[user_key].id
        u.effective_user.first_name = self.users[user_key].first_name
        u.effective_user.username = f"{user_key}_user"
        u.effective_user.last_name = "Test"
        u.effective_user.language_code = "uk"
        u.effective_user.is_bot = False
        
        u.callback_query = AsyncMock()
        u.callback_query.data = data
        u.callback_query.message = AsyncMock()
        u.callback_query.edit_message_text = AsyncMock()
        
        # Also fix update.message for error handlers
        u.message = AsyncMock()
        u.message.reply_text = AsyncMock()
        return u

    async def test_full_flow(self):
        self.log("--- Testing Claim Lifecycle ---", "INFO")
        from bot.handlers.project import view_project_items, add_to_basket_action, view_user_claims, claim_done_action, verify_claim_action, view_claim_info, basket_confirm_action
        
        ctx = Mock()
        ctx.user_data = {}
        
        # 1. Participant Views Items - Should be able to Add to Basket
        upd = self.create_mock('part', f"proj_items_{self.project_id}")
        await view_project_items(upd, ctx, user=self.users['part'])
        
        # 2. Add to Basket
        upd = self.create_mock('part', f"basket_add_{self.project_id}_{self.item_id}")
        ctx.user_data['project_id'] = self.project_id
        await add_to_basket_action(upd, ctx, user=self.users['part'])
        
        # 2.5 Confirm Basket (Claim Creation)
        upd = self.create_mock('part', f"basket_confirm_{self.project_id}")
        await basket_confirm_action(upd, ctx, user=self.users['part'])
        
        # 3. View Items AGAIN - Should show PENDING (Clock)
        # Verify if it allows CLICKING logic or not.
        # This is where we suspect the bug. 
        # But purely running handlers won't tell us if the button is missing unless we inspect `keyboard` argument to `edit_message_text`.
        # For now, let's assume valid click flow if we knew the ID.
        
        # Get Claim ID from DB to proceed
        async with get_session() as session:
            from database.models import Claim
            from sqlalchemy import select
            res = await session.execute(select(Claim).where(Claim.item_id == self.item_id))
            claim = res.scalars().first()
            self.claim_id = claim.id
            
        self.log(f"Claim created: {self.claim_id}", "INFO")

        # 4. Try to click "Mark Done" (assuming user found a way, or we test if logic exists)
        # We want to see if `view_claim_info` HAS the button.
        upd = self.create_mock('part', f"claim_info_{self.project_id}_{self.claim_id}")
        
        # Hack to capture arguments
        # Hack to capture arguments
        captor = AsyncMock()
        upd.callback_query.edit_message_text = captor
        await view_claim_info(upd, ctx, user=self.users['part'])
        
        # Analyze keyboard
        args, kwargs = captor.call_args
        markup = kwargs.get('reply_markup')
        
        has_done_button = False
        if markup:
            for row in markup.inline_keyboard:
                for btn in row:
                    if "claim_done_" in btn.callback_data:
                        has_done_button = True
                        
        if has_done_button:
            self.log("Mark Done button EXISTS in detail view", "PASS")
        else:
            self.log("Mark Done button MISSING in detail view", "FAIL")
            
        # 5. Let's assume we force "Mark Done" action
        upd = self.create_mock('part', f"claim_done_{self.project_id}_{self.claim_id}")
        await claim_done_action(upd, ctx, user=self.users['part'])
        
        # 6. Organizer Verify
        # Check if organizer sees Verify button in `view_claim_info`?
        upd = self.create_mock('org', f"claim_info_{self.project_id}_{self.claim_id}")
        upd.callback_query.edit_message_text = captor # Reset captor?
        await view_claim_info(upd, ctx, user=self.users['org'])
        
        # Check keyboard again
        args, kwargs = captor.call_args
        markup = kwargs.get('reply_markup')
        
        has_verify_button = False
        if markup:
            for row in markup.inline_keyboard:
                for btn in row:
                    if "claim_verify_" in btn.callback_data:
                        has_verify_button = True
                        
        if has_verify_button:
            self.log("Verify button EXISTS for Organizer", "PASS")
        else:
            self.log("Verify button MISSING for Organizer", "FAIL")

    async def run(self):
        try:
            await self.setup()
            await self.test_full_flow()
            print("\n" + "="*30)
            print(f"SUMMARY: {self.passes} Passed, {self.fails} Failed")
            print("="*30)
        except Exception as e:
            self.log(f"CRITICAL ERROR: {e}", "FAIL")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    tester = ClaimLifecycleTester()
    asyncio.run(tester.run())
