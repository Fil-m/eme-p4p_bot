
import asyncio
import sys
import os
import io

# Fix encoding for Windows terminal
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Add the project root to sys.path
sys.path.insert(0, os.path.dirname(__file__))

from database.database import init_database, get_session
from database.crud import get_user_projects
from database.models import User

async def test_get_user_projects():
    init_database()
    async with get_session() as session:
        users_result = await session.execute(select(User))
        users = users_result.scalars().all()
        for u in users:
            projs = await get_user_projects(session, u.id)
            print(f"User {u.id} ({u.first_name}): {len(projs)} projects")
            for p in projs:
                print(f"  - Proj {p.id}: {p.title}")

if __name__ == "__main__":
    from sqlalchemy import select
    asyncio.run(test_get_user_projects())
