
import asyncio
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, text
from database.models import Project, Item

# Use the path from settings (hardcoded here for the script)
DATABASE_URL = "sqlite+aiosqlite:///d:/dev/eme-p4p_bot/data/eme_p4p.db"

async def check():
    engine = create_async_engine(DATABASE_URL)
    async_session = sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    
    async with async_session() as session:
        # Check Project 19
        print("Checking Project 19...")
        result = await session.execute(select(Project).where(Project.id == 19))
        project = result.scalar_one_or_none()
        
        if project:
            print(f"Project found: {project.id} - {project.title}")
            print(f"Status: {project.status}")
        else:
            print("Project 19 NOT found via ORM.")
            
            # Check via raw SQL to be sure
            print("Checking via raw SQL...")
            result = await session.execute(text("SELECT * FROM projects WHERE id = 19"))
            row = result.fetchone()
            if row:
                print(f"Project found via SQL: {row}")
            else:
                print("Project 19 NOT found via SQL either.")
        
        # Check all projects
        print("\nAll projects:")
        result = await session.execute(select(Project.id, Project.title))
        for p in result.all():
            print(f"{p.id}: {p.title}")

if __name__ == "__main__":
    asyncio.run(check())
