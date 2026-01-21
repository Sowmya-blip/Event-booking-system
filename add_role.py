import sqlite3

conn = sqlite3.connect("instance/database.db")
cursor = conn.cursor()

cursor.execute("ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'user'")

conn.commit()
conn.close()

print("Role column added successfully")
