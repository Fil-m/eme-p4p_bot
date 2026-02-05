
import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from database.database import init_database, get_session
from database.crud import get_all_projects, delete_project
from config.settings import DATABASE_URL

async def clean_database():
    """Deletes all projects from the database."""
    print("Starting database cleanup...")
    print(f"Using DB: {DATABASE_URL}")
    
    init_database()
    
    async with get_session() as session:
        projects = await get_all_projects(session)
        print(f"Found {len(projects)} projects.")
        
        if not projects:
            print("Database is already clean!")
            return

        for project in projects:
            print(f"Deleting project: {project.title} (ID: {project.id})")
            await delete_project(session, project.id)
            
        await session.commit()
        print("All projects deleted successfully.")

if __name__ == "__main__":
    try:
        if sys.platform == 'win32':
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        asyncio.run(clean_database())
    except Exception as e:
        print(f"Error during cleanup: {e}")
