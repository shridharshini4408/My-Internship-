from flask import Flask, request, redirect, session, flash, render_template_string
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db

app = Flask(__name__)
app.secret_key = "my_secret_key"

# Registration Form
@app.route('/', methods=['GET', 'POST'])
@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])

        db = get_db()
        cursor = db.cursor()

        try:
            cursor.execute(
                "INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
                (name, email, password)
            )
            db.commit()
            flash("Registration Successful! Please Login.")

            return redirect('/login')

        except mysql.connector.IntegrityError:
            flash("Email already exists!")

        finally:
            cursor.close()
            db.close()

    return render_template_string("""
    <h2>Registration Form</h2>
    {% with messages = get_flashed_messages() %}
        {% for msg in messages %}<p>{{ msg }}</p>{% endfor %}
    {% endwith %}
    <form method="POST">
        Name: <input type="text" name="name" required><br><br>
        Email: <input type="email" name="email" required><br><br>
        Password: <input type="password" name="password" required><br><br>
        <button type="submit">Register</button>
    </form>
    <p>Already registered? <a href="/login">Login</a></p>
    """)


# Login Form
@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        db = get_db()
        cursor = db.cursor(dictionary=True)

        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()

        cursor.close()
        db.close()

        if user and check_password_hash(user['password'], password):
            session['name'] = user['name']
            return redirect('/dashboard')

        else:
            flash("Invalid Email or Password!")

    return render_template_string("""
    <h2>Login Form</h2>
    {% with messages = get_flashed_messages() %}
        {% for msg in messages %}<p>{{ msg }}</p>{% endfor %}
    {% endwith %}
    <form method="POST">
        Email: <input type="email" name="email" required><br><br>
        Password: <input type="password" name="password" required><br><br>
        <button type="submit">Login</button>
    </form>
    <p>New user? <a href="/register">Register</a></p>
    """)


# Dashboard
@app.route('/dashboard')
def dashboard():

    if 'name' not in session:
        return redirect('/login')

    return render_template_string("""
    <h1>Welcome {{ name }}!</h1>
    <h3>Login Successful</h3>
    <a href="/logout">Logout</a>
    """, name=session['name'])


# Logout
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')


if __name__ == '__main__':
    app.run(debug=True)
