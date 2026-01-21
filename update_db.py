import sqlite3

conn = sqlite3.connect("instance/database.db")

conn.execute("""
ALTER TABLE events ADD COLUMN status TEXT DEFAULT 'pending'
""")

conn.commit()
conn.close()

print("✅ status column added to events table")
