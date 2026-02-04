
import asyncio
import sys
import os
import io

# Fix encoding for Windows terminal
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Add the project root to sys.path
sys.path.insert(0, os.path.dirname(__file__))

from database.database import init_database, get_session
from database.models import User, Project, ProjectParticipant
from sqlalchemy import select

async def list_db():
    init_database()
    async with get_session() as session:
        # List users
        users_result = await session.execute(select(User))
        users = users_result.scalars().all()
        print(f"--- USERS ({len(users)}) ---")
        for u in users:
            print(f"ID: {u.id}, TG: {u.telegram_id}, Name: {u.first_name}")
            
        # List projects
        projects_result = await session.execute(select(Project))
        projects = projects_result.scalars().all()
        print(f"\n--- PROJECTS ({len(projects)}) ---")
        for p in projects:
            print(f"ID: {p.id}, CreatorID: {p.creator_id}, Title: {p.title}, Code: {p.invite_code}")
            
        # List participants
        parts_result = await session.execute(select(ProjectParticipant))
        parts = parts_result.scalars().all()
        print(f"\n--- PARTICIPANTS ({len(parts)}) ---")
        for pp in parts:
            print(f"ProjID: {pp.project_id}, UserID: {pp.user_id}")

if __name__ == "__main__":
    asyncio.run(list_db())
