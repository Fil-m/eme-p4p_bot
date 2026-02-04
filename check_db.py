"""
Quick database diagnostic script to check project and user state.
"""
import asyncio
import sqlite3

async def check_database():
    import os
    # Connect to SQLite database - check multiple possible locations
    db_paths = [
        'data/eme_p4p.db',
        'data/bot.db',
        'bot.db',
        'database/bot.db'
    ]
    
    db_path = None
    for path in db_paths:
        if os.path.exists(path):
            db_path = path
            break
    
    if not db_path:
        print("ERROR: Could not find database file!")
        print("Checked paths:", db_paths)
        return
    
    print(f"Using database: {db_path}\n")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("=" * 60)
    print("USERS:")
    print("=" * 60)
    cursor.execute("SELECT id, telegram_id, first_name, username FROM users")
    for row in cursor.fetchall():
        print(f"ID: {row[0]}, Telegram ID: {row[1]}, Name: {row[2] or 'N/A'}, Username: {row[3] or 'N/A'}")
    
    print("\n" + "=" * 60)
    print("PROJECTS:")
    print("=" * 60)
    cursor.execute("SELECT id, creator_id, title, invite_code, status FROM projects")
    for row in cursor.fetchall():
        print(f"ID: {row[0]}, Creator: {row[1]}, Title: {row[2]}, Code: {row[3]}, Status: {row[4]}")
    
    print("\n" + "=" * 60)
    print("PROJECT PARTICIPANTS:")
    print("=" * 60)
    cursor.execute("SELECT id, project_id, user_id, joined_at FROM project_participants")
    rows = cursor.fetchall()
    if rows:
        for row in rows:
            print(f"ID: {row[0]}, Project: {row[1]}, User: {row[2]}, Joined: {row[3]}")
    else:
        print("(EMPTY - No participants recorded!)")
    
    print("\n" + "=" * 60)
    print("CLAIMS:")
    print("=" * 60)
    cursor.execute("""
        SELECT c.id, c.user_id, c.item_id, c.status
        FROM claims c
        LIMIT 10
    """)
    rows = cursor.fetchall()
    if rows:
        for row in rows:
            print(f"Claim ID: {row[0]}, User: {row[1]}, Item: {row[2]}, Status: {row[3]}")
    else:
        print("(No claims yet)")
    
    print("\n" + "=" * 60)
    print("CONTRIBUTIONS:")
    print("=" * 60)
    cursor.execute("""
        SELECT id, user_id, project_id, amount
        FROM contributions
        LIMIT 10
    """)
    rows = cursor.fetchall()
    if rows:
        for row in rows:
            print(f"Contrib ID: {row[0]}, User: {row[1]}, Project: {row[2]}, Amount: {row[3]}")
    else:
        print("(No contributions yet)")
    
    conn.close()

if __name__ == "__main__":
    asyncio.run(check_database())
