"""
Targeted callback handler test to identify exact issue.
"""
import asyncio
import sys
import os
from unittest.mock import Mock, AsyncMock

sys.path.insert(0, os.path.dirname(__file__))

from database.database import init_database, create_tables
from database.crud import get_or_create_user, create_project


async def test_callback_mock():
    """Test if callback handlers work with proper mocking."""
    print("=" * 60)
    print("Testing Callback Handlers")
    print("=" * 60)
    
    init_database()
    await create_tables()
    
    # Create test data
    from database.database import get_session
    async with get_session() as session:
        user = await get_or_create_user(session, 111111, "Test User", "testuser")
        project = await create_project(
            session,
            creator_id=user.id,
            title="Callback Test",
            invite_code="CBTEST",
            description="Testing callbacks"
        )
        project_id = project.id
        await session.commit()
    
    print(f"\n✓ Created test project ID: {project_id}\n")
    
    # Test 1: view_project_dashboard
    print("Test 1: view_project_dashboard")
    try:
        from bot.handlers.project import view_project_dashboard
        
        # Create proper mock
        update = Mock()
        update.effective_user = Mock()
        update.effective_user.id = 111111
        update.effective_user.first_name = "Test User"
        update.effective_user.username = "testuser"
        update.effective_user.last_name = None
        update.effective_user.language_code = "uk"
        
        # Callback query mock
        update.callback_query = AsyncMock()
        update.callback_query.data = f"proj_view_{project_id}"
        update.callback_query.answer = AsyncMock()
        update.callback_query.edit_message_text = AsyncMock()
        update.callback_query.message = AsyncMock()
        update.message = None
        
        context = Mock()
        context.user_data = {}
        
        # Call handler
        await view_project_dashboard(update, context)
        
        # Check results
        if update.callback_query.answer.called:
            print("  ✅ query.answer() was called")
        else:
            print("  ❌ query.answer() was NOT called")
        
        if update.callback_query.edit_message_text.called:
            print("  ✅ query.edit_message_text() was called")
            call_args = update.callback_query.edit_message_text.call_args
            print(f"  📝 Message text includes: {str(call_args)[:100]}...")
        else:
            print("  ❌ query.edit_message_text() was NOT called")
        
    except Exception as e:
        print(f"  🔥 ERROR: {e}")
        import traceback
        traceback.print_exc()
    
    # Test 2: view_add_category
    print("\nTest 2: view_add_category")
    try:
        from bot.handlers.project import view_add_category
        
        update2 = Mock()
        update2.effective_user = update.effective_user
        update2.callback_query = AsyncMock()
        update2.callback_query.data = f"cat_add_{project_id}"
        update2.callback_query.answer = AsyncMock()
        update2.callback_query.edit_message_text = AsyncMock()
        update2.callback_query.message = AsyncMock()
        update2.message = None
        
        context2 = Mock()
        context2.user_data = {}
        
        await view_add_category(update2, context2)
        
        if update2.callback_query.answer.called:
            print("  ✅ query.answer() was called")
        else:
            print("  ❌ query.answer() was NOT called")
        
        if update2.callback_query.edit_message_text.called:
            print("  ✅ query.edit_message_text() was called")
        else:
            print("  ❌ query.edit_message_text() was NOT called")
        
    except Exception as e:
        print(f"  🔥 ERROR: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 60)


if __name__ == "__main__":
    asyncio.run(test_callback_mock())
