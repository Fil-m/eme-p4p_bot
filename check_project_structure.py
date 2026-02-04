"""Check project structure in database."""
import asyncio
import sys
sys.path.insert(0, '.')

from database.database import get_session
from database.crud import get_project_by_id

async def main():
    async with get_session() as session:
        project = await get_project_by_id(session, 1)
        
        if not project:
            print("❌ Project not found!")
            return
        
        print(f"✅ Project: {project.title}")
        print(f"📁 Categories: {len(project.categories)}")
        
        for cat in project.categories:
            print(f"\n  {cat.icon} {cat.name}")
            print(f"    Items: {len(cat.items)}")
            for item in cat.items:
                print(f"      • {item.name} (qty: {item.quantity_total})")

if __name__ == "__main__":
    asyncio.run(main())
