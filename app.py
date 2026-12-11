import hmac
import math
import os
import re
from datetime import date, datetime, time, timedelta
from functools import wraps

import click
from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from mysql.connector import Error, errorcode
from werkzeug.security import check_password_hash, generate_password_hash

from database import execute, fetch_all, fetch_one, get_connection


load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "development-only-change-this-secret-before-deploying"
)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "0") == "1"

TIME_SLOTS = [
    time(hour=hour, minute=minute)
    for hour in range(10, 18)
    for minute in (0, 30)
]


@app.context_processor
def inject_helpers():
    def csrf_token():
        if "_csrf_token" not in session:
            session["_csrf_token"] = os.urandom(32).hex()
        return session["_csrf_token"]

    return {"csrf_token": csrf_token, "current_year": datetime.now().year}


@app.before_request
def validate_csrf_token():
    if request.method == "POST":
        submitted = request.form.get("_csrf_token", "")
        saved = session.get("_csrf_token", "")
        if not saved or not submitted or not hmac.compare_digest(saved, submitted):
            abort(400, description="Your form session expired. Please reload and try again.")


def customer_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "admin_id" not in session:
            flash("Please sign in as an administrator.", "warning")
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)

    return wrapped


def valid_email(value):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value))


def service_form_values(form):
    name = form.get("name", "").strip()
    description = form.get("description", "").strip()
    image_url = form.get("image_url", "").strip()
    try:
        price = float(form.get("price", ""))
        duration = int(form.get("duration_minutes", ""))
    except (TypeError, ValueError):
        return None
    if (
        not name
        or not description
        or not image_url
        or len(name) > 120
        or len(image_url) > 500
        or not math.isfinite(price)
        or price <= 0
        or price > 99999999.99
        or duration < 1
        or duration > 600
    ):
        return None
    return name, description, price, duration, image_url


@app.route("/")
def home():
    services = fetch_all(
        "SELECT id, name, description, price, duration_minutes, image_url "
        "FROM services WHERE is_active = TRUE ORDER BY id LIMIT 4"
    )
    testimonials = fetch_all(
        "SELECT f.rating, f.comment, u.name FROM feedback f "
        "JOIN users u ON u.id = f.user_id WHERE f.status = 'approved' "
        "ORDER BY f.created_at DESC LIMIT 3"
    )
    return render_template("index.html", services=services, testimonials=testimonials)


@app.route("/services")
def services():
    items = fetch_all(
        "SELECT id, name, description, price, duration_minutes, image_url "
        "FROM services WHERE is_active = TRUE ORDER BY name"
    )
    return render_template("services.html", services=items)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        if (
            not name
            or len(name) > 120
            or not valid_email(email)
            or len(email) > 190
            or len(phone) < 7
            or len(phone) > 30
            or len(password) < 8
        ):
            flash("Enter valid details. Your password must be at least 8 characters.", "danger")
            return render_template("register.html")
        try:
            execute(
                "INSERT INTO users (name, email, phone, password_hash) VALUES (%s, %s, %s, %s)",
                (name, email, phone, generate_password_hash(password)),
            )
        except Error as exc:
            if exc.errno == errorcode.ER_DUP_ENTRY:
                flash("An account with that email or phone number already exists.", "warning")
            else:
                app.logger.exception("Customer registration failed")
                flash("We couldn't create your account right now. Please try again.", "danger")
            return render_template("register.html")
        flash("Your account is ready. Please sign in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = fetch_one("SELECT * FROM users WHERE email = %s", (email,))
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Email or password is incorrect.", "danger")
            return render_template("login.html")
        session.clear()
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        destination = request.args.get("next", "")
        if destination.startswith("/") and not destination.startswith("//"):
            return redirect(destination)
        return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("home"))


@app.route("/book", methods=["GET", "POST"])
@customer_required
def book_appointment():
    service_list = fetch_all(
        "SELECT id, name, price, duration_minutes FROM services "
        "WHERE is_active = TRUE ORDER BY name"
    )
    profile = fetch_one(
        "SELECT name, phone FROM users WHERE id = %s", (session["user_id"],)
    )
    if request.method == "POST":
        try:
            service_id = int(request.form.get("service_id", ""))
            booking_date = date.fromisoformat(request.form.get("appointment_date", ""))
            booking_time = time.fromisoformat(request.form.get("time_slot", ""))
        except (TypeError, ValueError):
            flash("Choose a valid service, date and time.", "danger")
            return render_template(
                "book.html",
                services=service_list,
                min_date=date.today().isoformat(),
                customer=profile,
            )

        customer_name = request.form.get("customer_name", "").strip()
        customer_phone = request.form.get("customer_phone", "").strip()
        notes = request.form.get("notes", "").strip()
        if (
            booking_date < date.today()
            or booking_date > date.today() + timedelta(days=60)
            or booking_time not in TIME_SLOTS
            or (booking_date == date.today() and booking_time <= datetime.now().time())
            or not customer_name
            or len(customer_name) > 120
            or len(customer_phone) < 7
            or len(customer_phone) > 30
            or len(notes) > 1000
        ):
            flash("Please check the booking details and choose a date within the next 60 days.", "danger")
            return render_template(
                "book.html",
                services=service_list,
                min_date=date.today().isoformat(),
                customer=profile,
            )

        selected_service = fetch_one(
            "SELECT id, duration_minutes FROM services "
            "WHERE id = %s AND is_active = TRUE",
            (service_id,),
        )
        if not selected_service:
            flash("That service is no longer available. Please choose another.", "warning")
            return render_template(
                "book.html",
                services=service_list,
                min_date=date.today().isoformat(),
                customer=profile,
            )
        appointment_end = datetime.combine(booking_date, booking_time) + timedelta(
            minutes=selected_service["duration_minutes"]
        )
        if appointment_end.time() > time(hour=18):
            flash("That treatment would finish after closing. Please choose an earlier time.", "warning")
            return render_template(
                "book.html",
                services=service_list,
                min_date=date.today().isoformat(),
                customer=profile,
            )

        try:
            appointment_id = execute(
                "INSERT INTO appointments "
                "(user_id, service_id, appointment_date, time_slot, customer_name, customer_phone, notes) "
                "SELECT %s, id, %s, %s, %s, %s, %s FROM services "
                "WHERE id = %s AND is_active = TRUE",
                (
                    session["user_id"],
                    booking_date,
                    booking_time,
                    customer_name,
                    customer_phone,
                    notes or None,
                    service_id,
                ),
            )
            if not appointment_id:
                flash("That service is no longer available. Please choose another.", "warning")
                return render_template(
                    "book.html",
                    services=service_list,
                    min_date=date.today().isoformat(),
                    customer=profile,
                )
        except Error as exc:
            if exc.errno == errorcode.ER_DUP_ENTRY:
                flash("That time was just booked. Please choose another available slot.", "warning")
            else:
                app.logger.exception("Appointment booking failed")
                flash("We couldn't save your booking right now. Please try again.", "danger")
            return render_template(
                "book.html",
                services=service_list,
                min_date=date.today().isoformat(),
                customer=profile,
            )
        flash("Appointment request received. We’ll confirm it shortly.", "success")
        return redirect(url_for("dashboard"))

    return render_template(
        "book.html",
        services=service_list,
        min_date=date.today().isoformat(),
        customer=profile,
    )


@app.route("/api/availability")
def availability():
    try:
        booking_date = date.fromisoformat(request.args.get("date", ""))
        service_id = int(request.args.get("service_id", ""))
    except (TypeError, ValueError):
        return jsonify({"slots": [], "error": "Choose a valid date and service."}), 400
    if booking_date < date.today() or booking_date > date.today() + timedelta(days=60):
        return jsonify({"slots": []})
    service = fetch_one(
        "SELECT id, duration_minutes FROM services WHERE id = %s AND is_active = TRUE",
        (service_id,),
    )
    if not service:
        return jsonify({"slots": [], "error": "That service is unavailable."}), 404
    booked = fetch_all(
        "SELECT TIME_FORMAT(time_slot, '%H:%i') AS time_slot "
        "FROM appointments WHERE appointment_date = %s "
        "AND status IN ('pending', 'approved')",
        (booking_date,),
    )
    occupied = {slot["time_slot"] for slot in booked}
    slots = [
        slot.strftime("%H:%M")
        for slot in TIME_SLOTS
        if slot.strftime("%H:%M") not in occupied
        and datetime.combine(booking_date, slot)
        + timedelta(minutes=service["duration_minutes"])
        <= datetime.combine(booking_date, time(hour=18))
        and not (
            booking_date == date.today()
            and slot <= datetime.now().time().replace(second=0, microsecond=0)
        )
    ]
    return jsonify({"slots": slots})


@app.route("/dashboard")
@customer_required
def dashboard():
    profile = fetch_one(
        "SELECT name, email, phone, created_at FROM users WHERE id = %s",
        (session["user_id"],),
    )
    appointments = fetch_all(
        "SELECT a.id, a.appointment_date, "
        "TIME_FORMAT(a.time_slot, '%h:%i %p') AS time_display, "
        "a.status, a.customer_name, "
        "s.name AS service_name, s.price FROM appointments a "
        "JOIN services s ON s.id = a.service_id WHERE a.user_id = %s "
        "ORDER BY a.appointment_date DESC, a.time_slot DESC",
        (session["user_id"],),
    )
    return render_template(
        "dashboard.html", profile=profile, appointments=appointments
    )


@app.route("/appointments/<int:appointment_id>/cancel", methods=["POST"])
@customer_required
def cancel_appointment(appointment_id):
    connection = get_connection()
    cursor = connection.cursor()
    try:
        cursor.execute(
            "UPDATE appointments SET status = 'cancelled' "
            "WHERE id = %s AND user_id = %s AND status = 'pending'",
            (appointment_id, session["user_id"]),
        )
        connection.commit()
        if cursor.rowcount:
            flash("Your pending appointment was cancelled.", "success")
        else:
            flash("Only pending appointments can be cancelled online.", "warning")
    except Error:
        connection.rollback()
        app.logger.exception("Appointment cancellation failed")
        flash("We couldn't cancel the appointment. Please try again.", "danger")
    finally:
        cursor.close()
        connection.close()
    return redirect(url_for("dashboard"))


@app.route("/feedback", methods=["POST"])
@customer_required
def submit_feedback():
    try:
        rating = int(request.form.get("rating", ""))
    except ValueError:
        rating = 0
    comment = request.form.get("comment", "").strip()
    if rating not in range(1, 6) or not comment or len(comment) > 1000:
        flash("Choose a rating and enter feedback of up to 1,000 characters.", "danger")
    else:
        execute(
            "INSERT INTO feedback (user_id, rating, comment) VALUES (%s, %s, %s)",
            (session["user_id"], rating, comment),
        )
        flash("Thank you! Your feedback will appear after review.", "success")
    return redirect(url_for("dashboard"))


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        admin = fetch_one("SELECT * FROM admin WHERE email = %s", (email,))
        if not admin or not check_password_hash(admin["password_hash"], password):
            flash("Email or password is incorrect.", "danger")
            return render_template("admin_login.html")
        session.clear()
        session["admin_id"] = admin["id"]
        session["admin_name"] = admin["name"]
        return redirect(url_for("admin_dashboard"))
    return render_template("admin_login.html")


@app.route("/admin/logout", methods=["POST"])
@admin_required
def admin_logout():
    session.clear()
    flash("Administrator signed out.", "info")
    return redirect(url_for("admin_login"))


@app.route("/admin")
@admin_required
def admin_dashboard():
    counts = fetch_one(
        "SELECT (SELECT COUNT(*) FROM users) AS customers, "
        "(SELECT COUNT(*) FROM appointments) AS appointments, "
        "(SELECT COUNT(*) FROM services WHERE is_active = TRUE) AS services, "
        "(SELECT COUNT(*) FROM feedback WHERE status = 'pending') AS pending_feedback"
    )
    appointments = fetch_all(
        "SELECT a.id, a.appointment_date, "
        "TIME_FORMAT(a.time_slot, '%h:%i %p') AS time_display, "
        "a.status, a.customer_name, "
        "a.customer_phone, u.email, s.name AS service_name FROM appointments a "
        "JOIN users u ON u.id = a.user_id JOIN services s ON s.id = a.service_id "
        "ORDER BY a.created_at DESC LIMIT 12"
    )
    customers = fetch_all(
        "SELECT id, name, email, phone, created_at FROM users ORDER BY created_at DESC LIMIT 8"
    )
    return render_template(
        "admin_dashboard.html",
        counts=counts,
        appointments=appointments,
        customers=customers,
    )


@app.route("/admin/services", methods=["GET", "POST"])
@admin_required
def admin_services():
    if request.method == "POST":
        values = service_form_values(request.form)
        if not values:
            flash("Please provide valid service details, a positive price and duration.", "danger")
        else:
            execute(
                "INSERT INTO services (name, description, price, duration_minutes, image_url) "
                "VALUES (%s, %s, %s, %s, %s)",
                values,
            )
            flash("Service added.", "success")
        return redirect(url_for("admin_services"))
    items = fetch_all("SELECT * FROM services ORDER BY is_active DESC, name")
    return render_template("admin_services.html", services=items)


@app.route("/admin/services/<int:service_id>/update", methods=["POST"])
@admin_required
def update_service(service_id):
    values = service_form_values(request.form)
    if not values:
        flash("Please provide valid service details, a positive price and duration.", "danger")
    else:
        execute(
            "UPDATE services SET name = %s, description = %s, price = %s, "
            "duration_minutes = %s, image_url = %s WHERE id = %s",
            (*values, service_id),
        )
        flash("Service updated.", "success")
    return redirect(url_for("admin_services"))


@app.route("/admin/services/<int:service_id>/toggle", methods=["POST"])
@admin_required
def toggle_service(service_id):
    service = fetch_one("SELECT id, is_active FROM services WHERE id = %s", (service_id,))
    if not service:
        flash("That service could not be found.", "warning")
        return redirect(url_for("admin_services"))
    if not service["is_active"]:
        execute("UPDATE services SET is_active = TRUE WHERE id = %s", (service_id,))
        flash("Service restored to the menu.", "success")
        return redirect(url_for("admin_services"))
    try:
        execute("DELETE FROM services WHERE id = %s", (service_id,))
        flash("Service deleted.", "success")
    except Error as exc:
        if exc.errno == errorcode.ER_ROW_IS_REFERENCED_2:
            execute(
                "UPDATE services SET is_active = FALSE WHERE id = %s",
                (service_id,),
            )
            flash("This service is in booking history, so it was archived instead.", "info")
        else:
            app.logger.exception("Service deletion failed")
            flash("We couldn't delete the service.", "danger")
    return redirect(url_for("admin_services"))


@app.route("/admin/appointments")
@admin_required
def admin_appointments():
    appointments = fetch_all(
        "SELECT a.id, a.appointment_date, "
        "TIME_FORMAT(a.time_slot, '%h:%i %p') AS time_display, "
        "a.status, a.customer_name, "
        "a.customer_phone, a.notes, u.email, s.name AS service_name, s.price "
        "FROM appointments a JOIN users u ON u.id = a.user_id "
        "JOIN services s ON s.id = a.service_id "
        "ORDER BY a.appointment_date DESC, a.time_slot DESC"
    )
    return render_template("admin_appointments.html", appointments=appointments)


@app.route("/admin/appointments/<int:appointment_id>/status", methods=["POST"])
@admin_required
def update_appointment_status(appointment_id):
    new_status = request.form.get("status", "")
    if new_status not in {"approved", "rejected", "completed"}:
        flash("Choose a valid appointment status.", "danger")
        return redirect(url_for("admin_appointments"))
    try:
        execute(
            "UPDATE appointments SET status = %s WHERE id = %s "
            "AND status IN ('pending', 'approved')",
            (new_status, appointment_id),
        )
    except Error as exc:
        if exc.errno == errorcode.ER_DUP_ENTRY:
            flash("That time slot is already occupied. This appointment could not be approved.", "warning")
            return redirect(url_for("admin_appointments"))
        raise
    flash("Appointment status updated.", "success")
    return redirect(url_for("admin_appointments"))


@app.route("/admin/feedback")
@admin_required
def admin_feedback():
    items = fetch_all(
        "SELECT f.id, f.rating, f.comment, f.status, f.created_at, u.name, u.email "
        "FROM feedback f JOIN users u ON u.id = f.user_id "
        "ORDER BY f.created_at DESC"
    )
    return render_template("admin_feedback.html", feedback=items)


@app.route("/admin/feedback/<int:feedback_id>/status", methods=["POST"])
@admin_required
def update_feedback_status(feedback_id):
    status = request.form.get("status", "")
    if status not in {"approved", "rejected"}:
        flash("Choose a valid feedback status.", "danger")
    else:
        execute(
            "UPDATE feedback SET status = %s WHERE id = %s",
            (status, feedback_id),
        )
        flash("Feedback status updated.", "success")
    return redirect(url_for("admin_feedback"))


@app.cli.command("create-admin")
def create_admin():
    """Create an administrator account without storing a plain-text password."""
    name = click.prompt("Administrator name").strip()
    email = click.prompt("Administrator email").strip().lower()
    password = click.prompt("Password (at least 8 characters)", hide_input=True)
    if not name or len(name) > 120 or not valid_email(email) or len(password) < 8:
        raise click.ClickException("Enter a valid name, email and password of at least 8 characters.")
    try:
        execute(
            "INSERT INTO admin (name, email, password_hash) VALUES (%s, %s, %s)",
            (name, email, generate_password_hash(password)),
        )
    except Error as exc:
        if exc.errno == errorcode.ER_DUP_ENTRY:
            raise click.ClickException("An administrator already uses that email.") from exc
        raise click.ClickException("Could not create the administrator; check the MySQL connection.") from exc
    click.echo("Administrator account created.")


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
