import os, re, secrets, sqlite3
from datetime import date, datetime, timedelta
from functools import wraps
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
CATEGORIES = ["Technical", "Cultural", "Sports", "Workshop", "Seminar"]
app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
                  DATABASE=os.path.join(BASE, "campus.db"), SESSION_COOKIE_SAMESITE="Lax")

def db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db

@app.teardown_appcontext
def close_db(_):
    if "db" in g:
        g.pop("db").close()

def query(sql, args=()):
    return db().execute(sql, args).fetchall()

def one(sql, args=()):
    return db().execute(sql, args).fetchone()

def run(sql, args=()):
    with db():
        return db().execute(sql, args)

def init_db():
    with open(os.path.join(BASE, "schema.sql")) as f:
        db().executescript(f.read())
    if one("SELECT 1 FROM users"):
        return
    add = "INSERT INTO users(name,email,roll_no,password,role) VALUES(?,?,?,?,?)"
    run(add, ("Administrator", "admin@campus.edu", None, generate_password_hash(os.environ.get("ADMIN_PASSWORD", "Admin@123")), "admin"))
    run(add, ("Demo Student", "student@campus.edu", "CS001", generate_password_hash("Student@123"), "student"))
    samples = [("CodeSprint Hackathon", "Technical", 7, "09:00", "Computer Lab 2", 60, "Build a working prototype in one day, in teams."),
               ("Rhythm Cultural Night", "Cultural", 12, "17:30", "Open Air Theatre", 300, "Music, dance and drama by student clubs."),
               ("Inter-Department Football", "Sports", 18, "07:00", "Main Ground", 80, "Knockout tournament between departments."),
               ("Git and GitHub Workshop", "Workshop", 4, "14:00", "Seminar Hall B", 40, "Hands-on version control. Bring a laptop."),
               ("Careers in AI Seminar", "Seminar", 25, "11:00", "Main Auditorium", 200, "Talk and Q&A on roles and skills in AI."),
               ("Robotics Demo Day", "Technical", -5, "10:00", "Innovation Centre", 50, "Student robots on show.")]
    for t, c, days, tm, venue, cap, desc in samples:
        run("INSERT INTO events(title,category,date,time,venue,capacity,description) VALUES(?,?,?,?,?,?,?)",
            (t, c, str(date.today() + timedelta(days=days)), tm, venue, cap, desc))
    run("INSERT INTO registrations(user_id,event_id) VALUES(2,6)")

@app.before_request
def load_user():
    g.user = one("SELECT * FROM users WHERE id=?", (session.get("uid"),))
    if request.method == "POST":
        token = session.get("csrf")
        if not token or not secrets.compare_digest(token.encode(), request.form.get("csrf", "").encode()):
            abort(400, "Your form expired. Go back, refresh the page and try again.")

@app.context_processor
def inject():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return {"user": g.get("user"), "csrf": session["csrf"], "categories": CATEGORIES, "today": str(date.today())}

def role(name):
    def wrap(view):
        @wraps(view)
        def inner(*a, **kw):
            if not g.user:
                flash("Please log in to continue.", "error")
                return redirect(url_for("admin_login" if name == "admin" else "login"))
            if g.user["role"] != name:
                abort(403)
            return view(*a, **kw)
        return inner
    return wrap

def get_event(eid):
    return one("SELECT * FROM events WHERE id=?", (eid,)) or abort(404)

EVENT_LIST = """SELECT e.*, (SELECT COUNT(*) FROM registrations r WHERE r.event_id=e.id AND r.status='registered') AS taken FROM events e"""

@app.route("/")
def index():
    q, cat, on = (request.args.get(k, "").strip() for k in ("q", "category", "date"))
    sql, args = EVENT_LIST + " WHERE e.date>=?", [str(date.today())]
    if q:
        sql += " AND (e.title LIKE ? OR e.venue LIKE ? OR e.description LIKE ?)"
        args += [f"%{q}%"] * 3
    if cat:
        sql += " AND e.category=?"
        args.append(cat)
    if on:
        sql += " AND e.date=?"
        args.append(on)
    mine = set()
    if g.user:
        mine = {r["event_id"] for r in query("SELECT event_id FROM registrations WHERE user_id=? AND status='registered'", (g.user["id"],))}
    return render_template("index.html", events=query(sql + " ORDER BY e.date,e.time", args), mine=mine, q=q, cat=cat, on=on)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name, email, roll = (request.form.get(k, "").strip() for k in ("name", "email", "roll_no"))
        pw = request.form.get("password", "")
        if len(name) < 2 or not roll or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            flash("Enter your name, roll number and a valid email.", "error")
        elif len(pw) < 8:
            flash("Password must be at least 8 characters.", "error")
        elif pw != request.form.get("confirm"):
            flash("Passwords do not match.", "error")
        else:
            try:
                run("INSERT INTO users(name,email,roll_no,password,role) VALUES(?,?,?,?,'student')",
                    (name, email.lower(), roll.upper(), generate_password_hash(pw)))
                flash("Account created. You can log in now.", "ok")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That email or roll number is already registered.", "error")
    return render_template("auth.html", mode="register")

def sign_in(kind):
    if request.method == "POST":
        u = one("SELECT * FROM users WHERE email=? AND role=?", (request.form.get("email", "").strip().lower(), kind))
        if u and check_password_hash(u["password"], request.form.get("password", "")):
            session.clear()
            session["uid"] = u["id"]
            return redirect(url_for("dashboard" if kind == "admin" else "index"))
        flash("Incorrect email or password.", "error")
    return render_template("auth.html", mode=kind)

@app.route("/login", methods=["GET", "POST"])
def login():
    return sign_in("student")

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    return sign_in("admin")

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.post("/events/<int:eid>/register")
@role("student")
def join(eid):
    e = get_event(eid)
    con = db()
    with con:
        con.execute("BEGIN IMMEDIATE")  # prevents overbooking
        taken = one("SELECT COUNT(*) FROM registrations WHERE event_id=? AND status='registered'", (eid,))[0]
        if e["date"] < str(date.today()):
            flash("Registration has closed for this event.", "error")
        elif one("SELECT 1 FROM registrations WHERE user_id=? AND event_id=? AND status='registered'", (g.user["id"], eid)):
            flash("You are already registered.", "error")
        elif taken >= e["capacity"]:
            flash("This event is full.", "error")
        else:
            con.execute("""INSERT INTO registrations(user_id,event_id) VALUES(?,?) ON CONFLICT(user_id,event_id)
                DO UPDATE SET status='registered', registered_at=CURRENT_TIMESTAMP""", (g.user["id"], eid))
            flash(f"Registered for {e['title']}.", "ok")
    return redirect(url_for("history"))

@app.post("/events/<int:eid>/cancel")
@role("student")
def cancel(eid):
    if get_event(eid)["date"] <= str(date.today()):
        flash("You can only cancel before the event day.", "error")
    else:
        run("UPDATE registrations SET status='cancelled' WHERE user_id=? AND event_id=?", (g.user["id"], eid))
        flash("Registration cancelled.", "ok")
    return redirect(url_for("history"))

@app.route("/my-registrations")
@role("student")
def history():
    rows = query("""SELECT r.*, e.title, e.date, e.venue, e.category FROM registrations r JOIN events e ON e.id=r.event_id
        WHERE r.user_id=? ORDER BY e.date DESC""", (g.user["id"],))
    return render_template("history.html", rows=rows)

@app.route("/admin")
@role("admin")
def dashboard():
    count = lambda sql, *a: one(sql, a)[0]
    stats = {"Total events": count("SELECT COUNT(*) FROM events"),
             "Upcoming events": count("SELECT COUNT(*) FROM events WHERE date>=?", str(date.today())),
             "Students": count("SELECT COUNT(*) FROM users WHERE role='student'"),
             "Active registrations": count("SELECT COUNT(*) FROM registrations WHERE status='registered'"),
             "Attendances": count("SELECT COUNT(*) FROM registrations WHERE attendance='present'")}
    by_cat = query("SELECT category, COUNT(*) AS n FROM events GROUP BY category ORDER BY n DESC")
    students = query("SELECT name,email,roll_no FROM users WHERE role='student' ORDER BY name")
    return render_template("dashboard.html", stats=stats, by_cat=by_cat, students=students,
                           events=query(EVENT_LIST + " ORDER BY e.date DESC"))

@app.route("/admin/events/new", methods=["GET", "POST"], defaults={"eid": None})
@app.route("/admin/events/<int:eid>/edit", methods=["GET", "POST"])
@role("admin")
def event_form(eid):
    data = dict(get_event(eid)) if eid else {}
    if request.method == "POST":
        keys = ("title", "category", "date", "time", "venue", "capacity", "description")
        data = {k: request.form.get(k, "").strip() for k in keys}
        try:
            if not all(data.values()) or data["category"] not in CATEGORIES:
                raise ValueError("Fill in every field.")
            try:
                data["date"] = datetime.strptime(data["date"], "%Y-%m-%d").date().isoformat()
                datetime.strptime(data["time"], "%H:%M")
                cap = int(data["capacity"])
            except ValueError:
                raise ValueError("Enter a valid date, time and capacity.")
            taken = one("SELECT COUNT(*) FROM registrations WHERE event_id=? AND status='registered'", (eid,))[0]
            if not max(1, taken) <= cap <= 100000:
                raise ValueError(f"Capacity must be between {max(1, taken)} and 100000.")
            if not eid and data["date"] < str(date.today()):
                raise ValueError("A new event cannot be in the past.")
            values = [data[k] for k in keys]
            if eid:
                run(f"UPDATE events SET {','.join(k + '=?' for k in keys)} WHERE id=?", values + [eid])
            else:
                run(f"INSERT INTO events({','.join(keys)}) VALUES(?,?,?,?,?,?,?)", values)
            flash("Event saved.", "ok")
            return redirect(url_for("dashboard"))
        except ValueError as err:
            flash(str(err), "error")
    return render_template("event_form.html", e=data, eid=eid)

@app.post("/admin/events/<int:eid>/delete")
@role("admin")
def delete_event(eid):
    get_event(eid)
    run("DELETE FROM events WHERE id=?", (eid,))
    flash("Event deleted.", "ok")
    return redirect(url_for("dashboard"))

@app.route("/admin/events/<int:eid>/students", methods=["GET", "POST"])
@role("admin")
def attendance(eid):
    e = get_event(eid)
    if request.method == "POST":
        if e["date"] > str(date.today()):
            flash("Attendance opens on the event day.", "error")
        else:
            for key, val in request.form.items():
                if key.startswith("a_") and val in ("present", "absent", ""):
                    run("UPDATE registrations SET attendance=? WHERE id=? AND event_id=? AND status='registered'",
                        (val or None, key[2:], eid))
            flash("Attendance saved.", "ok")
        return redirect(url_for("attendance", eid=eid))
    rows = query("""SELECT r.id, r.attendance, u.name, u.roll_no, u.email FROM registrations r JOIN users u ON u.id=r.user_id
        WHERE r.event_id=? AND r.status='registered' ORDER BY u.name""", (eid,))
    return render_template("attendance.html", e=e, rows=rows)

@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(500)
def error_page(err):
    return render_template("error.html", err=err), err.code

with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
