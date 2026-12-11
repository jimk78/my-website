from flask import Flask, request, redirect, session, render_template_string, abort
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
import secrets
from functools import wraps

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

# GLOBALWORK_GLOBAL_THEME
@app.after_request
def globalwork_theme(response):
    if response.mimetype == "text/html":
        css = """
<style>
* { box-sizing: border-box; }

html { scroll-behavior: smooth; }

body {
  font-family: Arial, sans-serif !important;
  background: #f3f6fa !important;
  color: #172b4d !important;
  margin: 0 !important;
  padding: 20px !important;
  line-height: 1.7;
}

h1, h2, h3 {
  color: #10243a;
  line-height: 1.25;
}

h1 { font-size: clamp(26px, 5vw, 38px); }
h2 { font-size: clamp(21px, 4vw, 29px); }

a {
  color: #087f8c;
  font-weight: 700;
  text-decoration: none;
}

a:hover { color: #c28b16; }

header {
  background: #10243a !important;
  color: white !important;
  padding: 18px 22px !important;
  border-radius: 14px;
  box-shadow: 0 5px 18px rgba(16,36,58,.12);
}

header h1 { color: #55d6c2 !important; }
header nav { display: flex; flex-wrap: wrap; gap: 16px; }
header nav a { color: white !important; }

button, .btn {
  display: inline-block;
  background: #087f8c !important;
  color: white !important;
  border: 0;
  border-radius: 10px;
  padding: 12px 22px;
  font-weight: 700;
  cursor: pointer;
  text-decoration: none;
  margin: 6px 4px 6px 0;
}

button:hover, .btn:hover { background: #10243a !important; }

input, textarea, select {
  display: block;
  width: 100%;
  max-width: 560px;
  padding: 13px;
  margin: 10px 0;
  border: 1px solid #cbd5e1;
  border-radius: 9px;
  background: white;
  font-size: 16px;
}

input:focus, textarea:focus, select:focus {
  outline: 2px solid #55d6c2;
  border-color: #087f8c;
}

form {
  max-width: 620px;
  background: white;
  padding: 25px;
  border-radius: 16px;
  box-shadow: 0 6px 24px rgba(16,36,58,.08);
}

.hero {
  background: linear-gradient(135deg,#10243a,#087f8c) !important;
  color: white !important;
  padding: 35px 25px !important;
  border-radius: 18px;
  margin: 22px 0;
}

.hero h1, .hero h2, .hero p { color: white !important; }

section, .card {
  border-radius: 14px;
}

.card {
  background: white;
  padding: 20px;
  margin: 12px 0;
  box-shadow: 0 5px 18px rgba(16,36,58,.07);
}

footer {
  background: #10243a !important;
  color: white !important;
  padding: 22px !important;
  border-radius: 14px;
  margin-top: 30px;
}

hr { border: 0; border-top: 1px solid #dce5ed; margin: 24px 0; }

@media (max-width: 600px) {
  body { padding: 10px !important; }
  header { padding: 15px !important; }
  header nav { gap: 10px; }
  form { padding: 17px; }
  button, .btn { max-width: 100%; }
  .hero { padding: 24px 17px !important; }
}
</style>
"""
        html = response.get_data(as_text=True)
        if "</head>" in html:
            html = html.replace("</head>", css + "</head>", 1)
        else:
            html = css + html
        response.set_data(html)
    return response


DB = "globalwork.db"


def database():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def setup():
    con = database()

    con.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT DEFAULT 'user',
        status TEXT DEFAULT 'active'
    )
    """)

    con.execute("""
    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        company TEXT NOT NULL,
        location TEXT,
        salary TEXT,
        description TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # New table for job applications. Existing users and jobs are preserved.
    con.execute("""
    CREATE TABLE IF NOT EXISTS applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        cover_letter TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(job_id, user_id),
        FOREIGN KEY(job_id) REFERENCES jobs(id) ON DELETE CASCADE,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)

    # Optional first admin account. Set these environment variables before
    # starting the app; never put a real password directly in this source file.
    admin_email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "")
    if admin_email and admin_password:
        existing_admin = con.execute(
            "SELECT id FROM users WHERE role='admin' LIMIT 1"
        ).fetchone()
        if not existing_admin:
            con.execute(
                """INSERT OR IGNORE INTO users(name, email, password, role)
                   VALUES(?, ?, ?, 'admin')""",
                (
                    os.environ.get("ADMIN_NAME", "GlobalWork Admin").strip(),
                    admin_email,
                    generate_password_hash(admin_password),
                ),
            )

    con.commit()
    con.close()


setup()


def csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(24)
    return session["csrf"]


def valid_csrf():
    return request.form.get("csrf") == session.get("csrf")


def current_user():
    if "user_id" not in session:
        return None

    con = database()
    user = con.execute(
        "SELECT * FROM users WHERE id=?",
        (session["user_id"],)
    ).fetchone()
    con.close()

    if not user or user["status"] != "active":
        session.clear()
        return None

    return user


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect("/login")
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        user = current_user()

        if not user:
            return redirect("/login")

        if user["role"] != "admin":
            return "Admin access only", 403

        return f(*args, **kwargs)
    return wrapper



@app.route("/")
def home():
    return render_template_string("""
    <!DOCTYPE html>
    <html lang="en">
    <head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>GlobalWork | Work Globally</title>
    <style>
    * {box-sizing:border-box;margin:0;padding:0}
    body {font-family:Arial,sans-serif;background:#f4f7fb;color:#172b4d}
    header {background:#10243a;color:white;padding:18px 5%;
    display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap}
    header h1 {color:#55d6c2}
    nav {display:flex;gap:18px;flex-wrap:wrap}
    nav a {color:white;text-decoration:none;font-weight:bold}
    .hero {padding:75px 20px;text-align:center;
    background:linear-gradient(135deg,#10243a,#087f8c);color:white}
    .hero h2 {font-size:clamp(30px,6vw,48px);margin-bottom:18px}
    .hero p {font-size:18px;line-height:1.7;margin-bottom:25px}
    .btn {display:inline-block;background:#e8b84a;color:#10243a;
    padding:14px 24px;border-radius:8px;text-decoration:none;
    font-weight:bold;margin:7px}
    section {padding:45px 6%;text-align:center}
    .cards {display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));
    gap:20px;margin-top:28px}
    .card {background:white;padding:28px 18px;border-radius:14px;
    box-shadow:0 5px 18px rgba(0,0,0,.07)}
    .card h3 {color:#087f8c;margin:12px 0}
    .card p {line-height:1.6}
    .icon {font-size:36px}
    .steps {background:#e9f2f7}
    footer {background:#10243a;color:white;text-align:center;padding:30px}
    @media(max-width:600px) {
      header {gap:15px}
      nav {gap:12px}
      .hero {padding:55px 18px}
    }
    </style>
    </head>
    <body>
    <header>
      <h1>🌍 GlobalWork</h1>
      <nav>
        <a href="/">Home</a>
        <a href="/jobs">Jobs</a>
        <a href="/register">Register</a>
        <a href="/login">Login</a>
      </nav>
    </header>

    <div class="hero">
      <h2>Work Globally. Earn Digitally.</h2>
      <p>Discover opportunities, sell services and connect
      with the world.</p>
      <a class="btn" href="/jobs">Explore Jobs</a>
      <a class="btn" href="/register">Join GlobalWork</a>
    </div>

    <section>
      <h2>Explore Our Platform</h2>
      <div class="cards">
        <div class="card">
          <div class="icon">💼</div>
          <h3>Online Jobs</h3>
          <p>Discover job opportunities from different places.</p>
          <a href="/jobs">Explore Jobs →</a>
        </div>
        <div class="card">
          <div class="icon">🛒</div>
          <h3>Marketplace</h3>
          <p>Buy and sell digital services and products.</p>
        </div>
        <div class="card">
          <div class="icon">💻</div>
          <h3>Freelancing</h3>
          <p>Connect with clients and offer professional skills.</p>
        </div>
        <div class="card">
          <div class="icon">🌐</div>
          <h3>Micro Jobs</h3>
          <p>Find smaller tasks and digital work opportunities.</p>
        </div>
      </div>
    </section>

    <section>
      <h2>Professional Services</h2>
      <div class="cards">
        <div class="card">
          <div class="icon">🗺️</div>
          <h3>GIS & Mapping</h3>
          <p>GIS mapping, ArcGIS and site plan services.</p>
        </div>
        <div class="card">
          <div class="icon">🪨</div>
          <h3>Geology</h3>
          <p>Geological research and technical services.</p>
        </div>
        <div class="card">
          <div class="icon">📊</div>
          <h3>Data Entry</h3>
          <p>Excel, Word and PowerPoint services.</p>
        </div>
        <div class="card">
          <div class="icon">✍️</div>
          <h3>Writing & Language</h3>
          <p>Writing, editing and translation services.</p>
        </div>
      </div>
    </section>

    <section class="steps">
      <h2>How GlobalWork Works</h2>
      <div class="cards">
        <div class="card"><h3>1. Create Account</h3>
        <p>Join our global community.</p></div>
        <div class="card"><h3>2. Explore</h3>
        <p>Discover jobs and services.</p></div>
        <div class="card"><h3>3. Connect</h3>
        <p>Connect with opportunities.</p></div>
      </div>
    </section>

    <footer>
      <h2>🌍 GlobalWork</h2>
      <p>Work Globally. Earn Digitally.</p>
      <p>© 2026 GlobalWork</p>
    </footer>
    </body>
    </html>
    """) 

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        if not valid_csrf():
            return "Invalid request. Please go back and try again.", 400

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email:
            return "Please enter your name and email.", 400

        if len(password) < 8:
            return "Password must contain at least 8 characters.", 400

        con = database()
        try:
            con.execute("""
            INSERT INTO users(name, email, password)
            VALUES(?,?,?)
            """, (name, email, generate_password_hash(password)))
            con.commit()
        except sqlite3.IntegrityError:
            con.close()
            return "Email already registered.", 400

        con.close()
        return redirect("/login")

    return render_template_string("""
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <h1>Create GlobalWork Account</h1>
    <form method="POST">
      <input type="hidden" name="csrf" value="{{token}}">
      <input name="name" placeholder="Full Name" required><br><br>
      <input name="email" type="email" placeholder="Email" required><br><br>
      <input name="password" type="password" minlength="8"
             placeholder="Password (at least 8 characters)" required><br><br>
      <button type="submit">Register</button>
    </form>
    <p><a href="/">Home</a></p>
    """, token=csrf())


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if not valid_csrf():
            return "Invalid request. Please go back and try again.", 400

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        con = database()
        user = con.execute(
            "SELECT * FROM users WHERE email=?",
            (email,)
        ).fetchone()
        con.close()

        if user and check_password_hash(user["password"], password):
            if user["status"] != "active":
                return "Account suspended.", 403

            session.clear()
            session["user_id"] = user["id"]

            if user["role"] == "admin":
                return redirect("/admin")
            return redirect("/dashboard")

        return "Invalid email or password.", 401

    return render_template_string("""
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <h1>GlobalWork Login</h1>
    <form method="POST">
      <input type="hidden" name="csrf" value="{{token}}">
      <input name="email" type="email" placeholder="Email" required><br><br>
      <input name="password" type="password" placeholder="Password" required><br><br>
      <button type="submit">Login</button>
    </form>
    <p><a href="/">Home</a></p>
    """, token=csrf())


@app.route("/admin")
@admin_required
def admin():
    con = database()

    users = con.execute(
        "SELECT * FROM users ORDER BY id DESC"
    ).fetchall()

    jobs = con.execute(
        "SELECT * FROM jobs ORDER BY id DESC"
    ).fetchall()

    total_users = con.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    total_jobs = con.execute(
        "SELECT COUNT(*) FROM jobs"
    ).fetchone()[0]

    total_applications = con.execute(
        "SELECT COUNT(*) FROM applications"
    ).fetchone()[0]

    con.close()

    return render_template_string("""
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <h1>👑 GLOBALWORK ADMIN</h1>
    <h2>Statistics</h2>
    <p>Total Users: {{total_users}}</p>
    <p>Total Jobs: {{total_jobs}}</p>
    <p>Total Applications: {{total_applications}}</p>

    <p><a href="/admin/jobs/new">➕ Post New Job</a></p>
    <p><a href="/admin/applications">📨 View Job Applications</a></p>

    <h2>Users</h2>
    {% for u in users %}
      <hr>
      {{u['name']}} - {{u['email']}} - {{u['role']}} - {{u['status']}}
    {% endfor %}

    <h2>Posted Jobs</h2>
    {% for j in jobs %}
      <hr>
      <strong>{{j['title']}}</strong> - {{j['company']}}
      <br><a href="/jobs/{{j['id']}}">View job</a>
    {% else %}
      <p>No jobs posted yet.</p>
    {% endfor %}

    <br><br><a href="/logout">Logout</a>
    """, users=users, jobs=jobs, total_users=total_users,
         total_jobs=total_jobs, total_applications=total_applications)


@app.route("/admin/jobs/new", methods=["GET", "POST"])
@admin_required
def new_job():
    if request.method == "POST":
        if not valid_csrf():
            return "Invalid request. Please go back and try again.", 400

        title = request.form.get("title", "").strip()
        company = request.form.get("company", "").strip()
        location = request.form.get("location", "").strip()
        salary = request.form.get("salary", "").strip()
        description = request.form.get("description", "").strip()

        if not all([title, company, description]):
            return "Please complete the required fields.", 400

        con = database()
        con.execute("""
        INSERT INTO jobs(title, company, location, salary, description)
        VALUES(?,?,?,?,?)
        """, (title, company, location, salary, description))
        con.commit()
        con.close()

        return redirect("/admin")

    return render_template_string("""
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <h1>➕ Post New Job</h1>
    <form method="POST">
      <input type="hidden" name="csrf" value="{{token}}">
      <input name="title" placeholder="Job Title" required><br><br>
      <input name="company" placeholder="Company Name" required><br><br>
      <input name="location" placeholder="Location"><br><br>
      <input name="salary" placeholder="Salary"><br><br>
      <textarea name="description" placeholder="Job Description"
                rows="6" required></textarea><br><br>
      <button type="submit">Publish Job</button>
    </form>
    <p><a href="/admin">Back to Admin</a></p>
    """, token=csrf())


@app.route("/jobs")
def jobs():
    con = database()
    all_jobs = con.execute(
        "SELECT * FROM jobs ORDER BY id DESC"
    ).fetchall()
    con.close()

    return render_template_string("""
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <h1>🌍 GlobalWork Opportunities</h1>
    {% for j in jobs %}
      <hr>
      <h2>{{j['title']}}</h2>
      <p>Company: {{j['company']}}</p>
      <p>Location: {{j['location'] or 'Not specified'}}</p>
      <p>Salary: {{j['salary'] or 'Not specified'}}</p>
      <p>{{j['description']}}</p>
      <a href="/jobs/{{j['id']}}">View Details / Apply</a>
    {% else %}
      <p>No jobs available yet.</p>
    {% endfor %}
    <p><a href="/">Home</a></p>
    """, jobs=all_jobs)


@app.route("/jobs/<int:job_id>")
def job_detail(job_id):
    con = database()
    job = con.execute(
        "SELECT * FROM jobs WHERE id=?", (job_id,)
    ).fetchone()
    con.close()

    if not job:
        abort(404)

    user = current_user()
    already_applied = False

    if user:
        con = database()
        existing = con.execute("""
        SELECT id FROM applications WHERE job_id=? AND user_id=?
        """, (job_id, user["id"])).fetchone()
        con.close()
        already_applied = existing is not None

    return render_template_string("""
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <h1>{{job['title']}}</h1>
    <p><strong>Company:</strong> {{job['company']}}</p>
    <p><strong>Location:</strong> {{job['location'] or 'Not specified'}}</p>
    <p><strong>Salary:</strong> {{job['salary'] or 'Not specified'}}</p>
    <h3>Job Description</h3>
    <p>{{job['description']}}</p>

    {% if not user %}
      <p><a href="/login">Login to apply</a></p>
    {% elif already_applied %}
      <p>You have already applied for this job.</p>
    {% else %}
      <h2>Apply for this Job</h2>
      <form method="POST" action="/apply/{{job['id']}}">
        <input type="hidden" name="csrf" value="{{token}}">
        <textarea name="cover_letter" rows="7"
          placeholder="Write a short cover letter..." required></textarea><br><br>
        <button type="submit">Submit Application</button>
      </form>
    {% endif %}
    <p><a href="/jobs">Back to Jobs</a></p>
    """, job=job, user=user, already_applied=already_applied, token=csrf())


@app.route("/apply/<int:job_id>", methods=["POST"])
@login_required
def apply(job_id):
    if not valid_csrf():
        return "Invalid request. Please go back and try again.", 400

    user = current_user()
    cover_letter = request.form.get("cover_letter", "").strip()

    if not cover_letter:
        return "Please write a short cover letter.", 400

    con = database()
    job = con.execute(
        "SELECT id FROM jobs WHERE id=?", (job_id,)
    ).fetchone()

    if not job:
        con.close()
        abort(404)

    try:
        con.execute("""
        INSERT INTO applications(job_id, user_id, cover_letter)
        VALUES(?,?,?)
        """, (job_id, user["id"], cover_letter))
        con.commit()
    except sqlite3.IntegrityError:
        con.close()
        return "You have already applied for this job.", 400

    con.close()
    return redirect("/dashboard")


@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()

    con = database()
    applications = con.execute("""
    SELECT applications.*, jobs.title, jobs.company
    FROM applications
    JOIN jobs ON jobs.id = applications.job_id
    WHERE applications.user_id=?
    ORDER BY applications.id DESC
    """, (user["id"],)).fetchall()
    con.close()

    return render_template_string("""
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <h1>Welcome {{user['name']}}!</h1>
    <h2>GlobalWork User Dashboard</h2>
    <p>Email: {{user['email']}}</p>
    <p><a href="/jobs">Explore Jobs</a></p>

    <h2>My Job Applications</h2>
    {% for a in applications %}
      <hr>
      <strong>{{a['title']}}</strong> - {{a['company']}}
      <p>Application Status: {{a['status']}}</p>
      <p>Applied: {{a['created_at']}}</p>
    {% else %}
      <p>You have not applied for any jobs yet.</p>
    {% endfor %}

    <br><a href="/logout">Logout</a>
    """, user=user, applications=applications)


@app.route("/admin/applications")
@admin_required
def admin_applications():
    con = database()
    applications = con.execute("""
    SELECT applications.*, users.name, users.email,
           jobs.title, jobs.company
    FROM applications
    JOIN users ON users.id = applications.user_id
    JOIN jobs ON jobs.id = applications.job_id
    ORDER BY applications.id DESC
    """).fetchall()
    con.close()

    return render_template_string("""
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <h1>📨 Job Applications</h1>
    {% for a in applications %}
      <hr>
      <h3>{{a['title']}} - {{a['company']}}</h3>
      <p>Applicant: {{a['name']}} ({{a['email']}})</p>
      <p>Cover Letter:</p>
      <p>{{a['cover_letter']}}</p>
      <p>Current Status: <strong>{{a['status']}}</strong></p>
      <form method="POST" action="/admin/applications/{{a['id']}}/status">
        <input type="hidden" name="csrf" value="{{token}}">
        <select name="status">
          <option value="Pending" {% if a['status']=='Pending' %}selected{% endif %}>Pending</option>
          <option value="Accepted" {% if a['status']=='Accepted' %}selected{% endif %}>Accepted</option>
          <option value="Rejected" {% if a['status']=='Rejected' %}selected{% endif %}>Rejected</option>
        </select>
        <button type="submit">Update Status</button>
      </form>
    {% else %}
      <p>No applications received yet.</p>
    {% endfor %}
    <p><a href="/admin">Back to Admin</a></p>
    """, applications=applications, token=csrf())


@app.route("/admin/applications/<int:application_id>/status", methods=["POST"])
@admin_required
def update_application_status(application_id):
    if not valid_csrf():
        return "Invalid request. Please go back and try again.", 400

    status = request.form.get("status")
    if status not in ("Pending", "Accepted", "Rejected"):
        return "Invalid application status.", 400

    con = database()
    result = con.execute(
        "UPDATE applications SET status=? WHERE id=?",
        (status, application_id)
    )
    con.commit()
    con.close()

    if result.rowcount == 0:
        abort(404)

    return redirect("/admin/applications")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")



# GLOBALWORK_CUSTOM_THEME: responsive visual design layer.
@app.after_request
def add_globalwork_theme(response):
    if response.mimetype == "text/html":
        html = response.get_data(as_text=True)
        if "GLOBALWORK_CUSTOM_THEME" not in html:
            theme = "\n<style>\n:root{--navy:#10243a;--navy2:#183b56;--teal:#087f8c;--gold:#e8b84a;--ink:#1c2935;--wash:#f2f6f8;--line:#dce5ea}\n*{box-sizing:border-box}\nhtml{background:var(--wash)}\nbody{max-width:920px;margin:24px auto;padding:28px 30px 36px;background:#fff;color:var(--ink);font-family:Inter,'Segoe UI',Arial,sans-serif;font-size:17px;line-height:1.65;border:1px solid var(--line);border-radius:18px;box-shadow:0 12px 36px rgba(16,36,58,.08)}\nh1{color:var(--navy);font-size:clamp(2rem,7vw,3rem);line-height:1.15;letter-spacing:-.04em;margin:0 0 22px}\nh2{color:var(--navy2);font-size:clamp(1.45rem,5vw,2rem);margin:28px 0 12px}\nh3{color:var(--navy2)} p{margin:10px 0 16px}\na{color:var(--teal);font-weight:650;text-decoration:none}a:hover{text-decoration:underline;color:var(--navy)}\nbutton,input[type=submit]{appearance:none;border:0;border-radius:10px;padding:12px 20px;background:var(--teal);color:white;font-size:1rem;font-weight:700;cursor:pointer;box-shadow:0 4px 12px rgba(8,127,140,.18)}\nbutton:hover,input[type=submit]:hover{background:var(--navy2)}\ninput,textarea,select{width:100%;max-width:100%;padding:13px 14px;border:1px solid #c8d5dd;border-radius:10px;background:#fbfdfe;color:var(--ink);font:inherit;margin-top:5px}\ntextarea{min-height:130px;resize:vertical}input:focus,textarea:focus,select:focus{outline:3px solid rgba(8,127,140,.15);border-color:var(--teal)}\nform{max-width:680px}hr{border:0;border-top:1px solid var(--line);margin:24px 0}strong{color:var(--navy)}\nbody>h1:first-of-type{padding:20px 22px;margin:-28px -30px 26px;color:white;background:linear-gradient(120deg,var(--navy),var(--navy2) 65%,var(--teal));border-radius:17px 17px 0 0;border-bottom:4px solid var(--gold)}\n@media(max-width:600px){body{margin:0;padding:20px 17px 30px;border:0;border-radius:0;box-shadow:none;font-size:16px}body>h1:first-of-type{margin:-20px -17px 22px;padding:22px 17px;border-radius:0}button{width:100%}}\n</style>\n"
            if "</head>" in html:
                html = html.replace("</head>", theme + "\\n</head>", 1)
            else:
                html = theme + html
            if '<meta name="viewport"' not in html:
                html = html.replace("<html>", '<html><head><meta name="viewport" content="width=device-width, initial-scale=1"></head>', 1)
            response.set_data(html)
    return response


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
