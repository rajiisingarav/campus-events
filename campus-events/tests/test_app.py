import os, sys, tempfile, unittest
from datetime import date, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import app, init_db, query

class AppTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        app.config.update(TESTING=True, DATABASE=os.path.join(self.tmp.name, "t.db"))
        with app.app_context():
            init_db()
        self.c = app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def post(self, url, **data):
        self.c.get("/")
        with self.c.session_transaction() as s:
            data["csrf"] = s["csrf"]
        return self.c.post(url, data=data, follow_redirects=True)

    def test_student_flow(self):
        form = dict(name="Asha", roll_no="cs9", email="a@x.edu", password="password1", confirm="password1")
        self.assertIn(b"Account created", self.post("/register", **form).data)
        self.assertIn(b"already registered", self.post("/register", **form).data)
        self.post("/login", email="a@x.edu", password="password1")
        self.assertIn(b"Registered for", self.post("/events/1/register").data)
        self.assertIn(b"already registered", self.post("/events/1/register").data)
        self.assertIn(b"closed", self.post("/events/6/register").data)
        self.assertIn(b"Registration cancelled", self.post("/events/1/cancel").data)
        self.assertIn(b"Registered for", self.post("/events/1/register").data)
        self.assertEqual(self.c.get("/admin").status_code, 403)

    def test_admin_flow(self):
        self.post("/admin/login", email="admin@campus.edu", password="Admin@123")
        self.assertIn(b"Admin dashboard", self.c.get("/admin").data)
        ev = dict(title="Quiz", category="Seminar", date=str(date.today() + timedelta(3)),
                  time="10:00", venue="Hall", capacity="5", description="Fun")
        self.assertIn(b"Event saved", self.post("/admin/events/new", **ev).data)
        ev["title"] = "Big Quiz"
        self.assertIn(b"Big Quiz", self.post("/admin/events/7/edit", **ev).data)
        ev["capacity"] = "abc"
        self.assertIn(b"valid date", self.post("/admin/events/7/edit", **ev).data)
        self.assertIn(b"Event deleted", self.post("/admin/events/7/delete").data)
        self.assertIn(b"Demo Student", self.c.get("/admin/events/6/students").data)
        self.post("/admin/events/6/students", a_1="present")
        with app.app_context():
            self.assertEqual(query("SELECT attendance FROM registrations")[0][0], "present")

    def test_search_and_errors(self):
        page = self.c.get("/?q=hackathon&category=Technical").data
        self.assertIn(b"CodeSprint", page)
        self.assertNotIn(b"Rhythm", page)
        self.assertEqual(self.c.get("/nope").status_code, 404)
        self.assertEqual(self.c.post("/login").status_code, 400)
        for url in ("/", "/login", "/register", "/admin/login"):
            self.assertEqual(self.c.get(url).status_code, 200)

if __name__ == "__main__":
    unittest.main()
