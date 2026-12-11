# Glamour Glow

A responsive beauty-parlour booking and management starter built with Flask, MySQL Connector, HTML, CSS, Bootstrap 5 and JavaScript.

## 1. Create the database

1. Install and start MySQL Server. MySQL Workbench is a graphical client; the app connects to the MySQL Server service.
2. Open `schema.sql` in MySQL Workbench and execute the full script. It creates the `beauty_parlour` database, all five tables, indexes, foreign keys, a slot-uniqueness constraint, and starter services.
3. Use a MySQL account that can read and write this database.

The database's unique active-slot constraint prevents two pending or approved appointments from occupying the same salon time. Rejected and cancelled bookings release their time; completed appointments remain in history but no longer block a future booking.

## 2. Configure and install

Open this folder in VS Code. In the VS Code terminal, create and activate a virtual environment:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create a local `.env` file from the example:

```powershell
Copy-Item .env.example .env
```

Open `.env` in VS Code and set `MYSQL_PASSWORD` to your MySQL root password. The app loads `.env` on startup, including when you run `python app.py` directly. `.env` is excluded from Git so your local password is not included in source control.

## 3. Create the first admin

With the virtual environment active and MySQL configured, run:

```powershell
python -m flask --app app create-admin
```

Enter an administrator name, email and password when prompted. The password is stored as a secure hash. Admin users are created through this command—not through public registration.

## 4. Run the website

```powershell
python app.py
```

Open `http://127.0.0.1:5000`. Customers can register, sign in, book services, view their booking history, cancel pending appointments and submit feedback. Administrators sign in from the **Admin portal** link in the footer and can manage services, appointments, customers and feedback.

## Project map

```text
app.py                      Flask routes, validation, sessions and admin CLI
database.py                 MySQL connection and small query helpers
schema.sql                  Database and starter service definitions
requirements.txt            Python dependencies
templates/                  Separate Jinja HTML pages
static/css/style.css        Responsive Glamour Glow design
static/js/main.js           Shared form confirmation behavior
static/js/booking.js        Appointment availability picker
static/images/              Place for locally hosted image assets
```

## Notes before production

- Replace `SECRET_KEY` with a long random value and keep it private. Set `COOKIE_SECURE=1` when serving the site over HTTPS.
- Serve Flask behind a production WSGI server and HTTPS; do not use Flask's development server in production.
- The included salon contact details, prices, address, and image links are sample content. Update them to reflect your business. The sample images and web fonts load from external providers, so an internet connection is required to display them.
- Appointment slots are shared across the salon (one booking per time). Adjust the schedule in `app.py` if your opening hours differ.
