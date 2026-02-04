"""
Comprehensive Integration Test - Multi-User Flow
Simulates real user interactions with the bot to identify broken functionality.
"""
import asyncio
import sys
import os
from datetime import datetime
from unittest.mock import Mock, AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.dirname(__file__))

from database.database import init_database, create_tables, get_session
from database.crud import get_or_create_user, get_user_projects
from database.models import CategoryType


class IntegrationTestRunner:
    """Simulate multi-user bot interactions."""
    
    def __init__(self):
        self.results = []
        self.errors = []
        
    def log(self, message: str, status: str = "INFO"):
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = {
            "PASS": "[PASS]",
            "FAIL": "[FAIL]",
            "ERROR": "[ERROR]",
            "INFO": "[INFO]",
            "TEST": "[TEST]"
        }.get(status, "      ")
        
        log_msg = f"[{timestamp}] {prefix} {message}"
        print(log_msg)
        
        if status in ["PASS", "FAIL", "ERROR"]:
            self.results.append((status, message))
    
    def mock_telegram_user(self, telegram_id: int, first_name: str, username: str):
        """Create a mock Telegram user."""
        user = Mock()
        user.id = telegram_id
        user.first_name = first_name
        user.username = username
        user.last_name = None
        user.language_code = "uk"
        return user
    
    def mock_update(self, telegram_user, message_text: str = "", callback_data: str = None):
        """Create a mock Update object."""
        update = Mock()
        update.effective_user = telegram_user
        
        if callback_data:
            # Callback query update
            update.message = None
            update.callback_query = AsyncMock()
            update.callback_query.data = callback_data
            update.callback_query.message = AsyncMock()
            update.callback_query.answer = AsyncMock()
        else:
            # Regular message update
            update.message = AsyncMock()
            update.message.text = message_text
            update.message.reply_text = AsyncMock()
            update.callback_query = None
        
        return update
    
    def mock_context(self, args=None):
        """Create a mock Context object."""
        context = Mock()
        context.args = args or []
        context.user_data = {}
        context.bot_data = {}
        return context
    
    async def test_user_registration(self):
        """Test 1: User registration via /start."""
        self.log("User Registration", "TEST")
        
        try:
            from bot.handlers.common import start
            
            # User 1: Creator
            user1_tg = self.mock_telegram_user(111111, "Creator User", "creator")
            update1 = self.mock_update(user1_tg, "/start")
            context1 = self.mock_context()
            
            await start(update1, context1)
            
            assert update1.message.reply_text.called, "Start didn't send message"
            self.log("User 1 (Creator) registered via /start", "PASS")
            
            # User 2: Participant
            user2_tg = self.mock_telegram_user(222222, "Participant User", "participant")
            update2 = self.mock_update(user2_tg, "/start")
            context2 = self.mock_context()
            
            await start(update2, context2)
            
            assert update2.message.reply_text.called, "Start didn't send message for User 2"
            self.log("User 2 (Participant) registered via /start", "PASS")
            
        except Exception as e:
            self.log(f"User Registration failed: {e}", "ERROR")
    
    async def test_project_creation_flow(self):
        """Test 2: Project creation conversation flow."""
        self.log("Project Creation Flow", "TEST")
        
        try:
            from bot.handlers.project import new_project_handler
            
            user_tg = self.mock_telegram_user(111111, "Creator User", "creator")
            
            # Start conversation
            update = self.mock_update(user_tg, "/new")
            context = self.mock_context()
            
            # Get the entry point
            entry_point = new_project_handler.entry_points[0]
            
            # Call entry handler
            result = await entry_point.callback(update, context)
            
            if result is None:
                self.log("Project creation flow initiated", "PASS")
            else:
                self.log(f"Project creation returned: {result}", "INFO")
            
        except Exception as e:
            self.log(f"Project Creation Flow failed: {e}", "ERROR")
    
    async def test_projects_list_empty(self):
        """Test 3: /projects command with no projects."""
        self.log("Projects List (Empty State)", "TEST")
        
        try:
            from bot.handlers.project import projects_list
            
            # New user with no projects
            user_tg = self.mock_telegram_user(333333, "New User", "newuser")
            update = self.mock_update(user_tg, "/projects")
            context = self.mock_context()
            
            await projects_list(update, context)
            
            # Check if "немає створених проектів" message was sent
            call_args = update.message.reply_text.call_args
            if call_args and "немає створених проектів" in str(call_args):
                self.log("Empty projects list message shown correctly", "PASS")
            else:
                self.log("Empty projects list message NOT shown", "FAIL")
            
        except Exception as e:
            self.log(f"Projects List (Empty) failed: {e}", "ERROR")
    
    async def test_projects_list_with_data(self):
        """Test 4: /projects command with existing project."""
        self.log("Projects List (With Data)", "TEST")
        
        try:
            from bot.handlers.project import projects_list
            from database.crud import create_project
            
            # User 1 (creator) should see their project
            async with get_session() as session:
                user = await get_or_create_user(session, 111111, "Creator User", "creator")
                
                # Create a project
                project = await create_project(
                    session,
                    creator_id=user.id,
                    title="Integration Test Project",
                    invite_code="INTTEST",
                    description="Test project for integration testing"
                )
                await session.commit()
            
            user_tg = self.mock_telegram_user(111111, "Creator User", "creator")
            update = self.mock_update(user_tg, "/projects")
            context = self.mock_context()
            
            await projects_list(update, context)
            
            # Check if message was sent with keyboard
            if update.message.reply_text.called:
                call_args = update.message.reply_text.call_args
                if call_args and "Твої проекти" in str(call_args):
                    self.log("Projects list shown with data", "PASS")
                else:
                    self.log("Projects list message incorrect", "FAIL")
            else:
                self.log("Projects list didn't send message", "FAIL")
            
        except Exception as e:
            self.log(f"Projects List (With Data) failed: {e}", "ERROR")
    
    async def test_join_via_invite_link(self):
        """Test 5: Join project via /start {invite_code}."""
        self.log("Join via Invite Link", "TEST")
        
        try:
            from bot.handlers.common import start
            
            # User 2 joins via invite code
            user_tg = self.mock_telegram_user(222222, "Participant User", "participant")
            update = self.mock_update(user_tg, "/start INTTEST")
            context = self.mock_context(args=["INTTEST"])
            
            await start(update, context)
            
            # Check if dashboard was shown
            if update.message.reply_text.called:
                call_args = update.message.reply_text.call_args
                if call_args and "Integration Test Project" in str(call_args):
                    self.log("User joined via invite link successfully", "PASS")
                else:
                    self.log("Invite link join message incorrect", "FAIL")
            else:
                self.log("Invite link join didn't send message", "FAIL")
            
        except Exception as e:
            self.log(f"Join via Invite Link failed: {e}", "ERROR")
    
    async def test_participant_sees_project(self):
        """Test 6: Participant sees project in /projects."""
        self.log("Participant Sees Project", "TEST")
        
        try:
            from bot.handlers.project import projects_list
            
            # User 2 (participant) should now see the project
            user_tg = self.mock_telegram_user(222222, "Participant User", "participant")
            update = self.mock_update(user_tg, "/projects")
            context = self.mock_context()
            
            await projects_list(update, context)
            
            # Verify via database
            async with get_session() as session:
                user = await get_or_create_user(session, 222222, "Participant User", "participant")
                projects = await get_user_projects(session, user.id)
                
                if len(projects) > 0:
                    self.log(f"Participant sees {len(projects)} project(s)", "PASS")
                else:
                    self.log("Participant doesn't see any projects", "FAIL")
            
        except Exception as e:
            self.log(f"Participant Sees Project failed: {e}", "ERROR")
    
    async def test_view_dashboard_callback(self):
        """Test 7: View project dashboard via callback."""
        self.log("View Dashboard Callback", "TEST")
        
        try:
            from bot.handlers.project import view_project_dashboard
            from database.crud import get_project_by_invite_code
            
            # Get project ID
            async with get_session() as session:
                project = await get_project_by_invite_code(session, "INTTEST")
                project_id = project.id if project else None
            
            if not project_id:
                self.log("Test project not found", "FAIL")
                return
            
            user_tg = self.mock_telegram_user(111111, "Creator User", "creator")
            update = self.mock_update(user_tg, callback_data=f"proj_view_{project_id}")
            context = self.mock_context()
            
            await view_project_dashboard(update, context)
            
            if update.callback_query.message.edit_text.called:
                self.log("Dashboard callback works", "PASS")
            else:
                self.log("Dashboard callback didn't edit message", "FAIL")
            
        except Exception as e:
            self.log(f"View Dashboard Callback failed: {e}", "ERROR")
    
    async def test_add_category_callback(self):
        """Test 8: Add category callback."""
        self.log("Add Category Callback", "TEST")
        
        try:
            from bot.handlers.project import view_add_category
            from database.crud import get_project_by_invite_code
            
            async with get_session() as session:
                project = await get_project_by_invite_code(session, "INTTEST")
                project_id = project.id if project else None
            
            if not project_id:
                self.log("Test project not found", "FAIL")
                return
            
            user_tg = self.mock_telegram_user(111111, "Creator User", "creator")
            update = self.mock_update(user_tg, callback_data=f"cat_add_{project_id}")
            context = self.mock_context()
            
            await view_add_category(update, context)
            
            if update.callback_query.message.edit_text.called:
                self.log("Add category callback works", "PASS")
            else:
                self.log("Add category callback didn't respond", "FAIL")
            
        except Exception as e:
            self.log(f"Add Category Callback failed: {e}", "ERROR")
    
    async def run_all_tests(self):
        """Run all integration tests."""
        print("=" * 70)
        print("MULTI-USER INTEGRATION TEST SUITE")
        print("=" * 70)
        print(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        
        tests = [
            self.test_user_registration,
            self.test_project_creation_flow,
            self.test_projects_list_empty,
            self.test_projects_list_with_data,
            self.test_join_via_invite_link,
            self.test_participant_sees_project,
            self.test_view_dashboard_callback,
            self.test_add_category_callback,
        ]
        
        for test in tests:
            try:
                await test()
            except Exception as e:
                self.log(f"Unexpected error in {test.__name__}: {e}", "ERROR")
            print()  # Blank line between tests
        
        # Summary
        print("=" * 70)
        print("TEST RESULTS SUMMARY")
        print("=" * 70)
        
        passed = sum(1 for status, _ in self.results if status == "PASS")
        failed = sum(1 for status, _ in self.results if status == "FAIL")
        errors = sum(1 for status, _ in self.results if status == "ERROR")
        total = passed + failed + errors
        
        print(f"Total: {total}")
        print(f"[PASS] Passed: {passed}")
        print(f"[FAIL] Failed: {failed}")
        print(f"[ERROR] Errors: {errors}")
        print("=" * 70)
        
        if failed > 0:
            print("\n[FAIL] Failed Tests:")
            for status, msg in self.results:
                if status == "FAIL":
                    print(f"  - {msg}")
        
        if errors > 0:
            print("\n[ERROR] Errors:")
            for status, msg in self.results:
                if status == "ERROR":
                    print(f"  - {msg}")
        
        # Save results
        with open("integration_test_results.txt", "w", encoding="utf-8") as f:
            f.write(f"Integration Test Results - {datetime.now()}\n")
            f.write("=" * 70 + "\n\n")
            for status, msg in self.results:
                f.write(f"{status}: {msg}\n")
        
        print(f"\nResults saved to: integration_test_results.txt")


async def main():
    # Initialize database
    init_database()
    await create_tables()
    
    # Run tests
    runner = IntegrationTestRunner()
    await runner.run_all_tests()


if __name__ == "__main__":
    asyncio.run(main())
