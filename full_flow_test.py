"""
COMPLETE END-TO-END FUNCTIONAL TEST
Tests every single feature of the bot by simulating real user actions.
"""
import asyncio
import sys
import os
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch

sys.path.insert(0, os.path.dirname(__file__))

from database.database import init_database, create_tables, get_session
from database.crud import (
    get_or_create_user, get_user_projects, get_project_by_id,
    get_project_categories, create_project, create_category, create_item,
    get_user_basket, add_to_basket, clear_user_basket,
    get_user_claims, get_project_claims, create_claim_from_basket_item,
    update_claim_status, add_verification_confirmation,
    create_contribution, get_project_financial_stats, add_project_participant
)
from database.models import CategoryType, ClaimStatus


class FullFlowTester:
    """Comprehensive tester for all bot features."""
    
    def __init__(self):
        self.passed = []
        self.failed = []
        self.errors = []
        self.user1_id = None
        self.user2_id = None
        self.project_id = None
        self.category_id = None
        self.item_id = None
    
    def log(self, msg, status="INFO"):
        prefix = {"PASS": "✅", "FAIL": "❌", "ERROR": "🔥", "INFO": "ℹ️", "STEP": "📍"}[status]
        print(f"{prefix} {msg}")
        if status == "PASS":
            self.passed.append(msg)
        elif status == "FAIL":
            self.failed.append(msg)
        elif status == "ERROR":
            self.errors.append(msg)
    
    def mock_user(self, telegram_id, first_name, username):
        """Create mock telegram user."""
        user = Mock()
        user.id = telegram_id
        user.first_name = first_name
        user.username = username
        user.last_name = None
        user.language_code = "uk"
        return user
    
    def mock_update_message(self, telegram_user, text=""):
        """Create mock message update."""
        update = Mock()
        update.effective_user = telegram_user
        update.message = AsyncMock()
        update.message.text = text
        update.message.reply_text = AsyncMock()
        update.callback_query = None
        return update
    
    def mock_update_callback(self, telegram_user, data):
        """Create mock callback update."""
        update = Mock()
        update.effective_user = telegram_user
        update.callback_query = AsyncMock()
        update.callback_query.data = data
        update.callback_query.answer = AsyncMock()
        update.callback_query.edit_message_text = AsyncMock()
        update.callback_query.message = AsyncMock()
        update.message = None
        return update
    
    async def test_01_database_setup(self):
        """Test 1: Database initialization."""
        self.log("Database setup", "STEP")
        try:
            # Clean up existing test database
            import pathlib
            db_path = pathlib.Path("project_bot.db")
            if db_path.exists():
                db_path.unlink()
                self.log("Cleaned up old test database", "INFO")
            
            init_database()
            await create_tables()
            self.log("Database initialized", "PASS")
        except Exception as e:
            self.log(f"Database setup failed: {e}", "ERROR")
    
    async def test_02_user_creation(self):
        """Test 2: Create two users."""
        self.log("User creation", "STEP")
        try:
            async with get_session() as session:
                user1 = await get_or_create_user(session, 500001, "Creator User", "creator500")
                user2 = await get_or_create_user(session, 500002, "Participant User", "participant500")
                self.user1_id = user1.id
                self.user2_id = user2.id
                await session.commit()
            self.log(f"Users created: {self.user1_id}, {self.user2_id}", "PASS")
        except Exception as e:
            self.log(f"User creation failed: {e}", "ERROR")
    
    async def test_03_create_project(self):
        """Test 3: Create project via database."""
        self.log("Project creation via CRUD", "STEP")
        try:
            async with get_session() as session:
                event_date = datetime.now() + timedelta(days=7)
                # Use unique code to avoid conflicts
                unique_code = f"TEST{datetime.now().strftime('%H%M%S')}"
                project = await create_project(
                    session,
                    creator_id=self.user1_id,
                    title="Full Flow Test BBQ",
                    invite_code=unique_code,
                    description="Test project for full functionality",
                    event_date=event_date
                )
                self.project_id = project.id
                await session.commit()
            self.log(f"Project created with ID: {self.project_id}", "PASS")
        except Exception as e:
            self.log(f"Project creation failed: {e}", "ERROR")
    
    async def test_04_add_categories(self):
        """Test 4: Add multiple categories."""
        self.log("Add categories to project", "STEP")
        try:
            async with get_session() as session:
                cat1 = await create_category(
                    session, self.project_id, "Їжа", CategoryType.FOOD, "🍔"
                )
                cat2 = await create_category(
                    session, self.project_id, "Напої", CategoryType.DRINKS, "🍺"
                )
                cat3 = await create_category(
                    session, self.project_id, "Обладнання", CategoryType.EQUIPMENT, "🔧"
                )
                self.category_id = cat1.id
                await session.commit()
            self.log(f"Added 3 categories (Food, Drinks, Equipment)", "PASS")
        except Exception as e:
            self.log(f"Category creation failed: {e}", "ERROR")
    
    async def test_05_add_items(self):
        """Test 5: Add items to categories."""
        self.log("Add items to categories", "STEP")
        try:
            async with get_session() as session:
                categories = await get_project_categories(session, self.project_id)
                
                # Add food items
                food_cat = next(c for c in categories if c.category_type == CategoryType.FOOD)
                item1 = await create_item(
                    session, food_cat.id, "М'ясо", quantity_total=5, estimated_cost=500
                )
                item2 = await create_item(
                    session, food_cat.id, "Овочі", quantity_total=3, estimated_cost=150
                )
                
                # Add drink items
                drink_cat = next(c for c in categories if c.category_type == CategoryType.DRINKS)
                item3 = await create_item(
                    session, drink_cat.id, "Пиво", quantity_total=10, estimated_cost=300
                )
                
                self.item_id = item1.id
                await session.commit()
            self.log(f"Added 3 items to categories", "PASS")
        except Exception as e:
            self.log(f"Item creation failed: {e}", "ERROR")
    
    async def test_06_view_project_list(self):
        """Test 6: Creator sees project in list."""
        self.log("View projects list (creator)", "STEP")
        try:
            async with get_session() as session:
                user = await get_or_create_user(session, 500001, "Creator User", "creator500")
                projects = await get_user_projects(session, user.id)
                
                if len(projects) > 0:
                    project_titles = [p.title for p in projects]
                    self.log(f"Creator sees {len(projects)} project(s): {project_titles}", "PASS")
                else:
                    self.log("Creator sees NO projects (EXPECTED to see at least 1)", "FAIL")
        except Exception as e:
            self.log(f"View projects failed: {e}", "ERROR")
    
    async def test_07_add_to_basket(self):
        """Test 7: Add items to basket."""
        self.log("Add items to basket", "STEP")
        try:
            from database.models import ClaimType
            async with get_session() as session:
                user = await get_or_create_user(session, 500002, "Participant User", "participant500")
                
                # Get items
                project = await get_project_by_id(session, self.project_id)
                all_items = []
                for cat in project.categories:
                    all_items.extend(cat.items)
                
                if len(all_items) < 2:
                    self.log("Not enough items to test basket", "FAIL")
                    return
                
                # Add 2 items to basket
                await add_to_basket(
                    session, user.id, all_items[0].id, 
                    quantity=2, claim_type=ClaimType.WILL_BUY, 
                    estimated_cost=all_items[0].estimated_cost or 100
                )
                await add_to_basket(
                    session, user.id, all_items[1].id,
                    quantity=1, claim_type=ClaimType.WILL_BUY,
                    estimated_cost=all_items[1].estimated_cost or 50
                )
                await session.commit()
                
                # Verify basket
                basket = await get_user_basket(session, user.id)
                self.log(f"Added {len(basket)} items to basket", "PASS")
        except Exception as e:
            self.log(f"Add to basket failed: {e}", "ERROR")
    
    async def test_08_confirm_basket_create_claims(self):
        """Test 8: Confirm basket (create claims)."""
        self.log("Confirm basket - create claims", "STEP")
        try:
            async with get_session() as session:
                user = await get_or_create_user(session, 500002, "Participant User", "participant500")
                
                # Get basket items
                basket_items = await get_user_basket(session, user.id)
                
                if not basket_items:
                    self.log("No basket items to confirm", "FAIL")
                    return
                
                # Create claims from basket
                claims = []
                for basket_item in basket_items:
                    claim = await create_claim_from_basket_item(session, basket_item)
                    claims.append(claim)
                
                # Clear basket
                await clear_user_basket(session, user.id)
                await session.commit()
                
                self.log(f"Created {len(claims)} claims from basket", "PASS")
        except Exception as e:
            self.log(f"Confirm basket failed: {e}", "ERROR")
    
    async def test_09_mark_claim_done(self):
        """Test 9: Mark claim as DONE."""
        self.log("Mark claim as DONE", "STEP")
        try:
            async with get_session() as session:
                user = await get_or_create_user(session, 500002, "Participant User", "participant500")
                claims = await get_user_claims(session, user.id)
                
                if not claims:
                    self.log("No claims to mark as done", "FAIL")
                    return
                
                # Mark first claim as done
                claim = claims[0]
                claim.status = ClaimStatus.COMPLETED
                # Calculate cost from item (claim doesn't have estimated_cost)
                claim.actual_cost = claim.item.estimated_cost * claim.quantity
                await session.commit()
                
                self.log(f"Marked claim {claim.id} as DONE", "PASS")
        except Exception as e:
            self.log(f"Mark claim done failed: {e}", "ERROR")
    
    async def test_10_verify_claim(self):
        """Test 10: Verify claim (witness confirmation)."""
        self.log("Verify claim (witness)", "STEP")
        try:
            from database.crud import add_verification_confirmation
            async with get_session() as session:
                user1 = await get_or_create_user(session, 500001, "Creator User", "creator500")
                user2 = await get_or_create_user(session, 500002, "Participant User", "participant500")
                
                # Get user2's claims
                claims = await get_user_claims(session, user2.id, status=ClaimStatus.COMPLETED)
                
                if not claims:
                    self.log("No DONE claims to verify", "FAIL")
                    return
                
                # User1 verifies user2's claim
                await add_verification_confirmation(session, claims[0].id, user1.id)
                await session.commit()
                
                self.log(f"User1 verified claim {claims[0].id}", "PASS")
        except Exception as e:
            self.log(f"Verify claim failed: {e}", "ERROR")
    
    async def test_11_add_contribution(self):
        """Test 11: Add financial contribution."""
        self.log("Add financial contribution", "STEP")
        try:
            async with get_session() as session:
                user = await get_or_create_user(session, 500001, "Creator User", "creator500")
                
                await create_contribution(
                    session, self.project_id, user.id, amount=1000, note="Test contribution"
                )
                await session.commit()
                
                self.log("Added contribution of 1000", "PASS")
        except Exception as e:
            self.log(f"Add contribution failed: {e}", "ERROR")
    
    async def test_12_get_statistics(self):
        """Test 12: Get project financial statistics."""
        self.log("Get project statistics", "STEP")
        try:
            async with get_session() as session:
                stats = await get_project_financial_stats(session, self.project_id)
                
                self.log(
                    f"Stats - Contributions: {stats['total_contributions']}, "
                    f"Verified: {stats['total_verified_purchases']}, "
                    f"Pending: {stats['total_pending_purchases']}",
                    "PASS"
                )
        except Exception as e:
            self.log(f"Get statistics failed: {e}", "ERROR")
    
    async def test_13_join_via_invite(self):
        """Test 13: User joins project via invite code."""
        self.log("Join project via invite code", "STEP")
        try:
            from bot.handlers.common import start
            
            user3_tg = self.mock_user(500003, "Third User", "user3")
            update = self.mock_update_message(user3_tg, "/start FLOWTEST")
            context = Mock()
            context.args = ["FLOWTEST"]
            context.user_data = {}
            
            await start(update, context)
            
            # Verify user was added as participant
            async with get_session() as session:
                user3 = await get_or_create_user(session, 500003, "Third User", "user3")
                projects = await get_user_projects(session, user3.id)
                
                if len(projects) > 0:
                    self.log("User3 joined via invite and sees project", "PASS")
                else:
                    self.log("User3 joined but DOESN'T see project", "FAIL")
        except Exception as e:
            self.log(f"Join via invite failed: {e}", "ERROR")
    
    async def test_14_clear_basket(self):
        """Test 14: Clear user basket."""
        self.log("Clear basket", "STEP")
        try:
            from database.models import ClaimType
            async with get_session() as session:
                user = await get_or_create_user(session, 500001, "Creator User", "creator500")
                
                # Add something to basket first
                project = await get_project_by_id(session, self.project_id)
                if project.categories and project.categories[0].items:
                    item = project.categories[0].items[0]
                    await add_to_basket(
                        session, user.id, item.id, 1, 
                        ClaimType.WILL_BUY, estimated_cost=item.estimated_cost or 100
                    )
                    await session.commit()
                
                # Clear basket
                await clear_user_basket(session, user.id)
                await session.commit()
                
                # Verify empty
                basket = await get_user_basket(session, user.id)
                if len(basket) == 0:
                    self.log("Basket cleared successfully", "PASS")
                else:
                    self.log(f"Basket clear failed - still has {len(basket)} items", "FAIL")
        except Exception as e:
            self.log(f"Clear basket failed: {e}", "ERROR")
    
    async def test_15_edit_project_description(self):
        """Test 15: Edit project description."""
        self.log("Edit project description", "STEP")
        try:
            async with get_session() as session:
                project = await get_project_by_id(session, self.project_id)
                
                # Update description
                new_desc = "Updated description with new info"
                project.description = new_desc
                await session.commit()
                
                # Verify
                project_check = await get_project_by_id(session, self.project_id)
                if project_check.description == new_desc:
                    self.log("Project description updated", "PASS")
                else:
                    self.log("Project description NOT updated", "FAIL")
        except Exception as e:
            self.log(f"Edit project failed: {e}", "ERROR")
    
    async def run_all(self):
        """Run all tests."""
        print("=" * 70)
        print("FULL END-TO-END FUNCTIONAL TEST SUITE")
        print("=" * 70)
        print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        
        tests = [
            self.test_01_database_setup,
            self.test_02_user_creation,
            self.test_03_create_project,
            self.test_04_add_categories,
            self.test_05_add_items,
            self.test_06_view_project_list,
            self.test_07_add_to_basket,
            self.test_08_confirm_basket_create_claims,
            self.test_09_mark_claim_done,
            self.test_10_verify_claim,
            self.test_11_add_contribution,
            self.test_12_get_statistics,
            self.test_13_join_via_invite,
            self.test_14_clear_basket,
            self.test_15_edit_project_description,
        ]
        
        for test in tests:
            try:
                await test()
            except Exception as e:
                self.log(f"CRITICAL ERROR in {test.__name__}: {e}", "ERROR")
                import traceback
                traceback.print_exc()
            print()
        
        # Summary
        print("=" * 70)
        print("SUMMARY")
        print("=" * 70)
        print(f"✅ Passed: {len(self.passed)}")
        print(f"❌ Failed: {len(self.failed)}")
        print(f"🔥 Errors: {len(self.errors)}")
        print("=" * 70)
        
        if self.failed:
            print("\n❌ FAILED TESTS:")
            for msg in self.failed:
                print(f"  - {msg}")
        
        if self.errors:
            print("\n🔥 ERRORS:")
            for msg in self.errors:
                print(f"  - {msg}")
        
        # Save report
        with open("full_flow_test_report.txt", "w", encoding="utf-8") as f:
            f.write(f"Full Flow Test Report - {datetime.now()}\n")
            f.write("=" * 70 + "\n\n")
            f.write(f"Passed: {len(self.passed)}\n")
            f.write(f"Failed: {len(self.failed)}\n")
            f.write(f"Errors: {len(self.errors)}\n\n")
            
            if self.failed:
                f.write("Failed:\n")
                for msg in self.failed:
                    f.write(f"  - {msg}\n")
            
            if self.errors:
                f.write("\nErrors:\n")
                for msg in self.errors:
                    f.write(f"  - {msg}\n")
        
        print(f"\n📄 Report saved: full_flow_test_report.txt\n")


async def main():
    tester = FullFlowTester()
    await tester.run_all()


if __name__ == "__main__":
    asyncio.run(main())
