import sqlite3

conn = sqlite3.connect("instance/database.db")
cursor = conn.cursor()

try:
    cursor.execute("ALTER TABLE bookings ADD COLUMN ticket_id TEXT")
    print("✅ ticket_id column added successfully")
except Exception as e:
    print("⚠️ ticket_id column already exists or error:", e)

conn.commit()
conn.close()
