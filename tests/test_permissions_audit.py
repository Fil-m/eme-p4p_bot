import asyncio
import sys
import os
from unittest.mock import Mock, AsyncMock

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.database import init_database, create_tables, get_session
from database.crud import (
    get_or_create_user, create_project, create_category, create_item,
    get_project_by_id, add_project_participant, create_claim_from_basket_item,
    get_user_claims, add_verification_confirmation, update_claim_status
)
from database.models import CategoryType, ClaimStatus, VerificationType, ClaimType, Claim, Item, Category, VerificationConfirmation
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

class PermissionAuditor:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.project_id = None
        self.organizer_id = None
        self.participant_id = None
        self.item_id = None
        self.claim_id = None

    def log(self, msg, status="INFO"):
        prefix = {"PASS": "[PASS]", "FAIL": "[FAIL]", "ERROR": "[ERROR]", "INFO": "[INFO]"}[status]
        try:
            print(f"{prefix} {msg}")
        except UnicodeEncodeError:
            print(f"{prefix} {msg.encode('ascii', 'replace').decode()}")
        if status == "PASS": self.passed += 1
        elif status == "FAIL": self.failed += 1

    async def setup(self):
        """Setup users and project."""
        self.log("Setting up environment...", "INFO")
        init_database()
        await create_tables()
        
        async with get_session() as session:
            # Create users
            org = await get_or_create_user(session, 8881, "Organizer", "org")
            part = await get_or_create_user(session, 8882, "Hacker", "hack")
            self.organizer_id = org.id
            self.participant_id = part.id
            
            # Create project with random invite code
            import random
            code = f"SEC{random.randint(1000, 9999)}"
            project = await create_project(session, org.id, "Secure Party", code)
            self.project_id = project.id
            
            # Add participant
            await add_project_participant(session, project.id, part.id)
            
            # Add category and item
            cat = await create_category(session, project.id, "General", CategoryType.TASKS)
            item = await create_item(
                session, cat.id, "Test Item", 
                quantity_total=1, estimated_cost=100,
                verification_type=VerificationType.WITNESSES
            )
            self.item_id = item.id
            
            await session.commit()
            self.log(f"Setup complete. Project {self.project_id}, Item {self.item_id}", "INFO")

    async def test_unauthorized_delete(self):
        """Test if participant can delete an item (Direct Exploit)."""
        self.log("--- Testing Unauthorized Deletion ---", "INFO")
        
        # We simulate the handler logic directly or via the function call if possible.
        # Since we can't easily run the handler stack without telegram context, 
        # we check the implementation behavior we observed.
        # But wait, crud.delete_item doesn't check permissions. The Handler SHOULD.
        # We will mock the handler call structure to see if logic *would* prevent it.
        
        # Actually, let's verify if the CRUD layer has checks (it shouldn't)
        # And then we report that the Handler layer is missing them based on our static analysis 
        # combined with a functional test if we import the handler.
        
        from bot.handlers.project import item_delete_action
        
        # Mock Update and Context
        update = Mock()
        # Fix Mock User for @db_session decorator
        update.effective_user.id = 8882
        
        # Make reply_text an AsyncMock because wrapper calls await
        update.effective_message.reply_text = AsyncMock()
        update.effective_user.username = "hacker_user"
        update.effective_user.first_name = "Hacker"
        update.effective_user.last_name = "Test"
        update.effective_user.is_bot = False
        
        # Helper to avoid SQL error with Mocks
        db_user_part = Mock()
        db_user_part.id = self.participant_id
        
        update.callback_query = AsyncMock()
        update.callback_query.data = f"item_del_{self.project_id}_{self.item_id}"
        # Mock message for reply/edit
        update.callback_query.message = AsyncMock()
        
        # Run handler
        try:
            # We must await the handler
            await item_delete_action(update, None, user=db_user_part)
            
            # If we are here, it likely succeeded (didn't raise error)
            # Check if item still exists
            async with get_session() as session:
                from database.crud import get_item_by_id
                item = await get_item_by_id(session, self.item_id)
                if item is None:
                    self.log("Participant successfully deleted item! (SECURITY FAIL)", "FAIL")
                else:
                    self.log("Item deletion blocked or failed.", "PASS")
                    
        except Exception as e:
            self.log(f"Handler error: {e}", "ERROR")

    async def test_verification_flow(self):
        """Test verification logic."""
        self.log("--- Testing Verification Flow ---", "INFO")
        
        async with get_session() as session:
            # 1. Create a claim for Organizer
            from database.models import BasketItem
            
            # Create a new item to verify
            cat = await create_category(session, self.project_id, "Verif", CategoryType.TASKS)
            item = await create_item(
                session, cat.id, "Task to Verify", 
                quantity_total=1, estimated_cost=0, 
                verification_type=VerificationType.WITNESSES 
            )
            
            # Create confirmed claim directly
            from database.models import Claim
            claim = Claim(
                item_id=item.id, user_id=self.organizer_id, 
                quantity=1, claim_type=ClaimType.WILL_DO, 
                status=ClaimStatus.COMPLETED 
            )
            session.add(claim)
            await session.commit()
            self.claim_id = claim.id
            self.log(f"Created claim {claim.id} in COMPLETED status", "INFO")
            
            # 2. Participant tries to verify it
            from bot.handlers.project import verify_claim_action
            
            update = Mock()
            update.effective_user.id = 8882
            update.effective_user.username = "hacker_user"
            update.effective_user.first_name = "Hacker"
            update.effective_user.last_name = "Test"
            update.effective_user.is_bot = False
            
            update.callback_query = AsyncMock()
            update.callback_query.data = f"claim_verify_{self.project_id}_{self.claim_id}"
            update.callback_query.message = AsyncMock()
            
            db_user_part = Mock()
            db_user_part.id = self.participant_id
            
            await verify_claim_action(update, None, user=db_user_part)
            
            # 3. Check status
            await session.refresh(claim)
            # Refresh relationship
            await session.execute(select(Claim).where(Claim.id == self.claim_id).options(selectinload(Claim.verification_confirmations)))
            
            if claim.status == ClaimStatus.VERIFIED:
                self.log("Claim verified successfully by witness.", "PASS")
            else:
                self.log(f"Claim status is {claim.status}", "INFO")
                # Reload manually to be sure about confirmations
                # Using a fresh query to check stats
                res = await session.execute(select(func.count()).where(VerificationConfirmation.claim_id == claim.id))
                count = res.scalar()
                self.log(f"Confirmations in DB: {count}", "INFO")
                
                if count > 0 and claim.status != ClaimStatus.VERIFIED:
                     self.log("Confirmations added but status NOT updated to VERIFIED. (Logic issue?)", "FAIL")

    async def run(self):
        await self.setup()
        await self.test_unauthorized_delete()
        await self.test_verification_flow()
        
        print("\n" + "="*30)
        print(f"Total: {self.passed + self.failed}, Passed: {self.passed}, Failed: {self.failed}")

if __name__ == "__main__":
    auditor = PermissionAuditor()
    asyncio.run(auditor.run())
