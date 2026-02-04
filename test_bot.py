"""
Comprehensive automated test suite for EME P4P Bot.
This script tests all major functionality without requiring a live Telegram connection.
"""
import asyncio
import sys
import os
from datetime import datetime
from unittest.mock import Mock, AsyncMock, MagicMock
from typing import List, Dict, Any

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from database.database import init_database, create_tables, get_session
from database.crud import (
    get_or_create_user, create_project, get_project_by_id,
    create_category, create_item, add_project_participant,
    get_user_projects, get_project_by_invite_code
)
from database.models import CategoryType, ProjectStatus


class TestResults:
    """Track test results."""
    def __init__(self):
        self.passed = []
        self.failed = []
        self.errors = []
    
    def log_pass(self, test_name: str):
        self.passed.append(test_name)
        print(f"✅ PASS: {test_name}")
    
    def log_fail(self, test_name: str, reason: str):
        self.failed.append((test_name, reason))
        print(f"❌ FAIL: {test_name}")
        print(f"   Reason: {reason}")
    
    def log_error(self, test_name: str, error: Exception):
        self.errors.append((test_name, str(error)))
        print(f"🔥 ERROR: {test_name}")
        print(f"   {type(error).__name__}: {error}")
    
    def summary(self):
        total = len(self.passed) + len(self.failed) + len(self.errors)
        print("\n" + "=" * 60)
        print("TEST SUMMARY")
        print("=" * 60)
        print(f"Total Tests: {total}")
        print(f"✅ Passed: {len(self.passed)}")
        print(f"❌ Failed: {len(self.failed)}")
        print(f"🔥 Errors: {len(self.errors)}")
        print("=" * 60)
        
        if self.failed:
            print("\nFailed Tests:")
            for name, reason in self.failed:
                print(f"  - {name}: {reason}")
        
        if self.errors:
            print("\nErrors:")
            for name, error in self.errors:
                print(f"  - {name}: {error}")


results = TestResults()


async def test_database_connection():
    """Test 1: Database initialization."""
    try:
        init_database()
        await create_tables()
        results.log_pass("Database Connection")
    except Exception as e:
        results.log_error("Database Connection", e)


async def test_user_creation():
    """Test 2: User creation and retrieval."""
    try:
        async with get_session() as session:
            user1 = await get_or_create_user(
                session, 12345, "Test User", "testuser"
            )
            assert user1.telegram_id == 12345
            assert user1.first_name == "Test User"
            
            # Test retrieval
            user2 = await get_or_create_user(
                session, 12345, "Test User", "testuser"
            )
            assert user1.id == user2.id
            
            results.log_pass("User Creation")
    except AssertionError as e:
        results.log_fail("User Creation", f"Assertion failed: {e}")
    except Exception as e:
        results.log_error("User Creation", e)


async def test_project_creation():
    """Test 3: Project creation."""
    try:
        async with get_session() as session:
            user = await get_or_create_user(session, 12345, "Test User", "testuser")
            
            project = await create_project(
                session,
                creator_id=user.id,
                title="Test Project",
                invite_code="TEST123",
                description="Test description"
            )
            
            assert project.title == "Test Project"
            assert project.invite_code == "TEST123"
            assert project.creator_id == user.id
            
            results.log_pass("Project Creation")
    except AssertionError as e:
        results.log_fail("Project Creation", f"Assertion failed: {e}")
    except Exception as e:
        results.log_error("Project Creation", e)


async def test_project_retrieval_by_code():
    """Test 4: Project retrieval by invite code."""
    try:
        async with get_session() as session:
            project = await get_project_by_invite_code(session, "TEST123")
            
            assert project is not None
            assert project.title == "Test Project"
            
            results.log_pass("Project Retrieval by Code")
    except AssertionError as e:
        results.log_fail("Project Retrieval by Code", f"Assertion failed: {e}")
    except Exception as e:
        results.log_error("Project Retrieval by Code", e)


async def test_category_creation():
    """Test 5: Category creation."""
    try:
        async with get_session() as session:
            project = await get_project_by_invite_code(session, "TEST123")
            
            category = await create_category(
                session,
                project_id=project.id,
                name="Test Category",
                category_type=CategoryType.FOOD,
                icon="🍔"
            )
            
            assert category.name == "Test Category"
            assert category.project_id == project.id
            
            results.log_pass("Category Creation")
    except AssertionError as e:
        results.log_fail("Category Creation", f"Assertion failed: {e}")
    except Exception as e:
        results.log_error("Category Creation", e)


async def test_item_creation():
    """Test 6: Item creation."""
    try:
        async with get_session() as session:
            from database.crud import get_project_categories
            project = await get_project_by_invite_code(session, "TEST123")
            categories = await get_project_categories(session, project.id)
            
            if not categories:
                results.log_fail("Item Creation", "No categories found")
                return
            
            item = await create_item(
                session,
                category_id=categories[0].id,
                name="Test Item",
                quantity_total=5,
                estimated_cost=100
            )
            
            assert item.name == "Test Item"
            assert item.quantity_total == 5
            
            results.log_pass("Item Creation")
    except AssertionError as e:
        results.log_fail("Item Creation", f"Assertion failed: {e}")
    except Exception as e:
        results.log_error("Item Creation", e)


async def test_project_participant():
    """Test 7: Add project participant."""
    try:
        async with get_session() as session:
            user2 = await get_or_create_user(session, 67890, "User Two", "user2")
            project = await get_project_by_invite_code(session, "TEST123")
            
            await add_project_participant(session, project.id, user2.id)
            await session.commit()
            
            # Verify participant was added
            projects = await get_user_projects(session, user2.id)
            project_ids = [p.id for p in projects]
            
            assert project.id in project_ids, "Project not found in user's project list"
            
            results.log_pass("Project Participant")
    except AssertionError as e:
        results.log_fail("Project Participant", f"Assertion failed: {e}")
    except Exception as e:
        results.log_error("Project Participant", e)


async def test_get_user_projects():
    """Test 8: Get user projects (creator + participant)."""
    try:
        async with get_session() as session:
            # Creator should see project
            user1 = await get_or_create_user(session, 12345, "Test User", "testuser")
            projects1 = await get_user_projects(session, user1.id)
            
            assert len(projects1) >= 1, f"Creator should see at least 1 project, got {len(projects1)}"
            
            # Participant should see project
            user2 = await get_or_create_user(session, 67890, "User Two", "user2")
            projects2 = await get_user_projects(session, user2.id)
            
            assert len(projects2) >= 1, f"Participant should see at least 1 project, got {len(projects2)}"
            
            results.log_pass("Get User Projects")
    except AssertionError as e:
        results.log_fail("Get User Projects", f"Assertion failed: {e}")
    except Exception as e:
        results.log_error("Get User Projects", e)


async def test_handler_start():
    """Test 9: /start handler."""
    try:
        from bot.handlers.common import start
        
        # Mock Telegram objects
        update = Mock()
        update.effective_user = Mock()
        update.effective_user.id = 99999
        update.effective_user.first_name = "Handler Test"
        update.effective_user.username = "handlertest"
        update.effective_user.last_name = None
        update.effective_user.language_code = "uk"
        update.message = AsyncMock()
        
        context = Mock()
        context.args = []
        
        # Call handler
        await start(update, context)
        
        # Verify message was sent
        assert update.message.reply_text.called, "Start handler didn't send message"
        
        results.log_pass("Handler: /start")
    except AssertionError as e:
        results.log_fail("Handler: /start", f"Assertion failed: {e}")
    except Exception as e:
        results.log_error("Handler: /start", e)


async def test_handler_projects_list():
    """Test 10: /projects handler."""
    try:
        from bot.handlers.project import projects_list
        
        # Mock objects
        update = Mock()
        update.effective_user = Mock()
        update.effective_user.id = 12345
        update.effective_user.first_name = "Test User"
        update.effective_user.username = "testuser"
        update.effective_user.last_name = None
        update.effective_user.language_code = "uk"
        update.message = AsyncMock()
        
        context = Mock()
        
        # Call handler
        await projects_list(update, context)
        
        # Verify message was sent
        assert update.message.reply_text.called, "Projects handler didn't send message"
        
        results.log_pass("Handler: /projects")
    except AssertionError as e:
        results.log_fail("Handler: /projects", f"Assertion failed: {e}")
    except Exception as e:
        results.log_error("Handler: /projects", e)


async def run_all_tests():
    """Run all tests in sequence."""
    print("=" * 60)
    print("🧪 EME P4P BOT - AUTOMATED TEST SUITE")
    print("=" * 60)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    tests = [
        ("Database Connection", test_database_connection),
        ("User Creation", test_user_creation),
        ("Project Creation", test_project_creation),
        ("Project Retrieval by Code", test_project_retrieval_by_code),
        ("Category Creation", test_category_creation),
        ("Item Creation", test_item_creation),
        ("Project Participant", test_project_participant),
        ("Get User Projects", test_get_user_projects),
        ("Handler: /start", test_handler_start),
        ("Handler: /projects", test_handler_projects_list),
    ]
    
    for name, test_func in tests:
        print(f"\n▶ Running: {name}")
        try:
            await test_func()
        except Exception as e:
            results.log_error(name, e)
    
    print("\n")
    results.summary()
    
    # Save results to file
    with open("test_results.txt", "w", encoding="utf-8") as f:
        f.write(f"Test Results - {datetime.now()}\n")
        f.write("=" * 60 + "\n")
        f.write(f"Passed: {len(results.passed)}\n")
        f.write(f"Failed: {len(results.failed)}\n")
        f.write(f"Errors: {len(results.errors)}\n\n")
        
        if results.failed:
            f.write("Failed Tests:\n")
            for name, reason in results.failed:
                f.write(f"  - {name}: {reason}\n")
        
        if results.errors:
            f.write("\nErrors:\n")
            for name, error in results.errors:
                f.write(f"  - {name}: {error}\n")
    
    print(f"\n📄 Results saved to: test_results.txt")


if __name__ == "__main__":
    asyncio.run(run_all_tests())
