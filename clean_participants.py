"""
Script to clean the project_participants table for testing.
"""
import sqlite3

def clean_participants():
    conn = sqlite3.connect('data/eme_p4p.db')
    cursor = conn.cursor()
    
    print("Cleaning project_participants table...")
    cursor.execute("DELETE FROM project_participants")
    conn.commit()
    
    count = cursor.execute("SELECT COUNT(*) FROM project_participants").fetchone()[0]
    print(f"✓ Table cleaned. Current count: {count}")
    
    # Show current projects
    print("\nCurrent projects:")
    cursor.execute("SELECT id, title, invite_code FROM projects")
    for row in cursor.fetchall():
        print(f"  - {row[1]} (Code: {row[2]}, ID: {row[0]})")
    
    conn.close()
    print("\n✓ Ready for testing!")

if __name__ == "__main__":
    clean_participants()
