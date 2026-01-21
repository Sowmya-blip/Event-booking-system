import sqlite3

conn = sqlite3.connect("instance/database.db")
cursor = conn.cursor()

# Change email to your organizer's email
cursor.execute("""
UPDATE users
SET role = 'organizer'
WHERE email = 'gayani@gmail.com'
""")

conn.commit()
conn.close()

print("Organizer role updated successfully")
