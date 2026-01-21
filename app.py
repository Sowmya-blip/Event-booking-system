import sqlite3
import uuid
from flask import Flask, render_template, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
from sqlite3 import IntegrityError


app = Flask(__name__)
app.secret_key = "secret123"

# =======================
# DATABASE CONNECTION
# =======================
def get_db_connection():
    conn = sqlite3.connect("instance/database.db")
    conn.row_factory = sqlite3.Row
    return conn


# =======================
# CREATE TABLES (STEP 1)
# SAFE TO RUN AGAIN
# =======================
def create_tables():
    conn = get_db_connection()

    # USERS
    conn.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        password TEXT,
        role TEXT
    )
    """)

    # EVENTS
    conn.execute("""
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        description TEXT,
        date TEXT,
        location TEXT,
        seats INTEGER,
        status TEXT
    )
    """)

    # BOOKINGS
    conn.execute("""
    CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        event_id INTEGER,
        booked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(user_id, event_id)
    )
    """)

    conn.commit()
    conn.close()

@app.route("/about")
def about():
    return render_template("about.html")

# =======================
# HOME
# =======================
@app.route("/")
def home():
    conn = get_db_connection()
    events = conn.execute(
        "SELECT * FROM events WHERE status='approved'"
    ).fetchall()
    conn.close()
    return render_template("index.html", events=events)


# =======================
# REGISTER
# =======================
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        conn = get_db_connection()
        conn.execute(
            "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
            (
                request.form["name"],
                request.form["email"],
                generate_password_hash(request.form["password"]),
                request.form["role"]
            )
        )
        conn.commit()
        conn.close()
        return redirect("/login")
    return render_template("register.html")


# =======================
# LOGIN
# =======================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE email=?",
            (request.form["email"],)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], request.form["password"]):
            session["user_id"] = user["id"]
            session["role"] = user["role"]

            return redirect("/dashboard")

        return "❌ Invalid login"
    return render_template("login.html")


# =======================
# DASHBOARD
# =======================
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()
    user = conn.execute(
        "SELECT * FROM users WHERE id=?",
        (session["user_id"],)
    ).fetchone()

    if user["role"] == "admin":
        conn.close()
        return redirect("/admin")

    events = conn.execute("""
        SELECT 
            events.*,
            bookings.id AS booking_id
        FROM events
        LEFT JOIN bookings
        ON events.id = bookings.event_id
        AND bookings.user_id = ?
    """, (session["user_id"],)).fetchall()

    conn.close()
    return render_template("dashboard.html", user=user, events=events)

# =======================
# CREATE EVENT
# =======================
@app.route("/organizer/create-event", methods=["GET", "POST"])
def organizer_create_event():
    if "user_id" not in session or session.get("role") != "organizer":
        return redirect("/dashboard")

    if request.method == "POST":
        conn = get_db_connection()
        conn.execute("""
            INSERT INTO events (title, description, date, location, seats, status)
            VALUES (?, ?, ?, ?, ?, 'pending')
        """, (
            request.form["title"],
            request.form["description"],
            request.form["date"],
            request.form["location"],
            request.form["seats"]
        ))
        conn.commit()
        conn.close()

        return redirect("/dashboard")

    return render_template("create_event.html")



# =======================
# BOOK EVENT
# =======================
@app.route("/book_event/<int:event_id>", methods=["POST"])
def book_event(event_id):
    if "user_id" not in session:
        return redirect("/login")

    ticket_id = "TKT-" + uuid.uuid4().hex[:8].upper()

    conn = get_db_connection()
    try:
        conn.execute(
            "INSERT INTO bookings (ticket_id, user_id, event_id) VALUES (?, ?, ?)",
            (ticket_id, session["user_id"], event_id)
        )
        conn.execute(
            "UPDATE events SET seats = seats - 1 WHERE id=?",
            (event_id,)
        )
        conn.commit()
    except IntegrityError:
        conn.close()
        return "❌ Already booked"

    conn.close()
    return redirect("/my_bookings")


# =======================
# MY BOOKINGS
# =======================
@app.route("/my_bookings")
def my_bookings():
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()
    bookings = conn.execute("""
        SELECT 
            bookings.ticket_id,
            events.title,
            events.date,
            events.location
        FROM bookings
        JOIN events ON bookings.event_id = events.id
        WHERE bookings.user_id=?
    """, (session["user_id"],)).fetchall()

    conn.close()
    return render_template("my_bookings.html", bookings=bookings)

# =======================
# CANCEL BOOKING
# =======================
@app.route("/cancel_booking/<int:booking_id>")
def cancel_booking(booking_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM bookings WHERE id=?", (booking_id,))
    conn.commit()
    conn.close()
    return redirect("/my_bookings")

# =======================
# ADMIN PANEL
# =======================
@app.route("/admin")
def admin():
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()
    user = conn.execute(
        "SELECT * FROM users WHERE id=?",
        (session["user_id"],)
    ).fetchone()

    if not user or user["role"] != "admin":
        conn.close()
        return "❌ Access denied"

    events = conn.execute(
        "SELECT * FROM events ORDER BY date"
    ).fetchall()

    conn.close()
    return render_template("admin.html", events=events)
# =======================
# ADMIN APPROVE / REJECT
# =======================
@app.route("/admin/event/<int:event_id>/<action>")
def admin_event_action(event_id, action):
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()
    user = conn.execute(
        "SELECT role FROM users WHERE id=?",
        (session["user_id"],)
    ).fetchone()

    if not user or user["role"] != "admin":
        conn.close()
        return "❌ Access denied"

    if action == "approve":
        conn.execute(
            "UPDATE events SET status='approved' WHERE id=?",
            (event_id,)
        )
    elif action == "reject":
        conn.execute(
            "UPDATE events SET status='rejected' WHERE id=?",
            (event_id,)
        )

    conn.commit()
    conn.close()
    return redirect("/admin")

# =======================
# ADMIN – MANAGE USERS
# =======================
@app.route("/admin/users")
def admin_users():
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()
    admin = conn.execute(
        "SELECT role FROM users WHERE id=?",
        (session["user_id"],)
    ).fetchone()

    if not admin or admin["role"] != "admin":
        conn.close()
        return "❌ Access denied"

    users = conn.execute(
        "SELECT id, name, email, role FROM users"
    ).fetchall()

    conn.close()
    return render_template("admin_users.html", users=users)


# =======================
# ADMIN – UPDATE USER ROLE
# =======================
@app.route("/admin/user/<int:user_id>/role", methods=["POST"])
def update_user_role(user_id):
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()
    admin = conn.execute(
        "SELECT role FROM users WHERE id=?",
        (session["user_id"],)
    ).fetchone()

    if not admin or admin["role"] != "admin":
        conn.close()
        return "❌ Access denied"

    new_role = request.form["role"]

    conn.execute(
        "UPDATE users SET role=? WHERE id=?",
        (new_role, user_id)
    )
    conn.commit()
    conn.close()

    return redirect("/admin/users")


# =======================
# ADMIN – DELETE USER
# =======================
@app.route("/admin/user/<int:user_id>/delete")
def delete_user(user_id):
    if "user_id" not in session:
        return redirect("/login")

    # ❌ Prevent admin deleting themselves
    if user_id == session["user_id"]:
        return "❌ You cannot delete yourself"

    conn = get_db_connection()
    admin = conn.execute(
        "SELECT role FROM users WHERE id=?",
        (session["user_id"],)
    ).fetchone()

    if not admin or admin["role"] != "admin":
        conn.close()
        return "❌ Access denied"

    conn.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()

    return redirect("/admin/users")



# =======================
# LOGOUT
# =======================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# =======================
# RUN
# =======================
if __name__ == "__main__":
    create_tables()
    app.run(debug=True)
