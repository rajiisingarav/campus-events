# Campus Event Management System
Flask + SQLite app with HTML, CSS and JavaScript.

## Features
Student sign-up and login, separate admin login and dashboard, event create/edit/delete, search and filters (text, category, date), registration with seat limits, cancellation, history, registered-student lists, attendance, statistics, responsive UI, validation and CSRF protection.

## Run it (Python 3.9+)
```bash
cd campus-events
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## Demo accounts
| Role | Email | Password |
|---|---|---|
| Admin (/admin/login) | admin@campus.edu | Admin@123 |
| Student (/login) | student@campus.edu | Student@123 |

## Database setup
Automatic: `campus.db` is created from `schema.sql` with sample data on first start. To reset, stop the app and delete `campus.db`.

Tables: `users`, `events`, `registrations` (status and attendance).

## Tests
```bash
python -m unittest discover -s tests -v
```

## Structure
```
campus-events/
  app.py  schema.sql  requirements.txt  README.md  .gitignore
  templates/   static/   tests/
```

## Upload to GitHub
Create an empty repository, then:
```bash
git init
git add .
git commit -m "Campus Event Management System"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/campus-events.git
git push -u origin main
```

## Before real use
The demo passwords are public. Set `ADMIN_PASSWORD` and `SECRET_KEY` environment variables before the first start, remove the demo student, and run behind a production server with HTTPS. `python app.py` is for local development.
