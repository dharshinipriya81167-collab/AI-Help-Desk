"""College Help Desk application.

Run locally:
    pip install flask
    python professional_helpdesk.py

Optional environment variables:
    SECRET_KEY       Flask session secret
    ADMIN_PASSWORD   Administrator password
    DATABASE_PATH    SQLite database path
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from functools import wraps
from typing import Any

from flask import Flask, abort, flash, redirect, render_template_string, request, session, url_for


# -----------------------------------------------------------------------------
# Application configuration
# -----------------------------------------------------------------------------
app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY", "dev-only-change-this-secret"),
    DATABASE_PATH=os.getenv("DATABASE_PATH", "helpdesk.db"),
    ADMIN_PASSWORD=os.getenv("ADMIN_PASSWORD", "admin123"),
)


# -----------------------------------------------------------------------------
# Database layer
# -----------------------------------------------------------------------------
def get_db() -> sqlite3.Connection:
    """Open a database connection configured to return named columns."""
    connection = sqlite3.connect(app.config["DATABASE_PATH"])
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    """Create the application tables when they do not already exist."""
    with closing(get_db()) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                subject TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        connection.commit()


def fetch_all_complaints() -> list[sqlite3.Row]:
    with closing(get_db()) as connection:
        return connection.execute(
            "SELECT * FROM complaints ORDER BY id DESC"
        ).fetchall()


# -----------------------------------------------------------------------------
# Authentication and validation helpers
# -----------------------------------------------------------------------------
VALID_STATUSES = {"Pending", "In Progress", "Resolved"}
DEPARTMENTS = ("CSE", "IT", "ECE", "EEE", "Mechanical", "Other")


def admin_required(view):
    """Allow access to a view only after administrator login."""
    @wraps(view)
    def protected_view(*args, **kwargs):
        if not session.get("is_admin"):
            flash("Please sign in as an administrator to continue.", "warning")
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)

    return protected_view


def clean_form_value(field_name: str, maximum_length: int = 500) -> str:
    """Read and normalize a form value with a reasonable length limit."""
    return request.form.get(field_name, "").strip()[:maximum_length]


# -----------------------------------------------------------------------------
# Reusable page templates
# -----------------------------------------------------------------------------
BASE_TEMPLATE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ title }} | Campus Help Desk</title>
  <style>
    :root {
      --primary: #5b3cc4;
      --primary-dark: #452b9b;
      --surface: #ffffff;
      --background: #f6f7fb;
      --text: #202235;
      --muted: #6f7285;
      --border: #e4e6ef;
      --success: #16794c;
      --warning: #a15c00;
      --shadow: 0 10px 30px rgba(38, 29, 82, .08);
    }
    * { box-sizing: border-box; }
    body { margin: 0; background: var(--background); color: var(--text);
           font-family: Inter, Arial, sans-serif; line-height: 1.5; }
    nav { background: var(--surface); border-bottom: 1px solid var(--border); }
    .nav-inner { max-width: 1080px; margin: auto; padding: 16px 22px;
                 display: flex; align-items: center; justify-content: space-between; gap: 20px; }
    .brand { color: var(--primary); font-size: 19px; font-weight: 800; text-decoration: none; }
    nav a { color: var(--muted); font-size: 14px; text-decoration: none; margin-left: 18px; }
    nav a:hover { color: var(--primary); }
    main { max-width: 1080px; margin: 30px auto; padding: 0 22px; }
    .hero { background: linear-gradient(135deg, #6546d7, #3e2797); color: white;
            padding: 42px; border-radius: 22px; box-shadow: var(--shadow); }
    .hero h1 { margin: 0 0 10px; font-size: clamp(28px, 5vw, 42px); }
    .hero p { margin: 6px 0; opacity: .9; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 18px; margin-top: 20px; }
    .card { background: var(--surface); border: 1px solid var(--border); border-radius: 16px;
            padding: 24px; box-shadow: var(--shadow); }
    .card h2, .card h3 { margin-top: 0; }
    .action-card { color: var(--text); text-decoration: none; transition: transform .15s, box-shadow .15s; }
    .action-card:hover { transform: translateY(-3px); box-shadow: 0 14px 32px rgba(38, 29, 82, .14); }
    .action-card strong { color: var(--primary); display: block; margin-bottom: 6px; }
    .muted { color: var(--muted); font-size: 14px; }
    label { display: block; font-weight: 700; font-size: 14px; margin: 16px 0 7px; }
    input, textarea, select { width: 100%; padding: 12px 13px; border: 1px solid var(--border);
      border-radius: 9px; font: inherit; background: white; color: var(--text); }
    textarea { min-height: 120px; resize: vertical; }
    input:focus, textarea:focus, select:focus { outline: 3px solid rgba(91, 60, 196, .16); border-color: var(--primary); }
    button, .button { display: inline-block; border: 0; border-radius: 9px; padding: 12px 18px;
      background: var(--primary); color: white; font: inherit; font-weight: 700; text-decoration: none; cursor: pointer; }
    button:hover, .button:hover { background: var(--primary-dark); }
    .button.secondary { background: #efedfb; color: var(--primary); }
    .flash { padding: 13px 15px; margin-bottom: 18px; border-radius: 10px; background: #eef0ff; color: var(--primary-dark); }
    .flash.success { background: #eaf8f0; color: var(--success); }
    .flash.warning, .flash.error { background: #fff3df; color: var(--warning); }
    .ticket { border-left: 4px solid var(--primary); background: #faf9ff; padding: 16px; margin-top: 18px; border-radius: 8px; }
    .ticket + .ticket { margin-top: 12px; }
    .status { display: inline-block; padding: 4px 9px; border-radius: 999px; background: #efedfb; color: var(--primary-dark); font-size: 12px; font-weight: 700; }
    footer { color: var(--muted); text-align: center; padding: 34px 20px; font-size: 13px; }
    @media (max-width: 640px) { .nav-inner { align-items: flex-start; flex-direction: column; } nav a { margin: 0 14px 0 0; } .hero { padding: 28px 22px; } }
  </style>
</head>
<body>
  <nav><div class="nav-inner">
    <a class="brand" href="{{ url_for('home') }}">Campus Help Desk</a>
    <div>
      <a href="{{ url_for('home') }}">Home</a>
      <a href="{{ url_for('chat') }}">Assistant</a>
      <a href="{{ url_for('complaint') }}">Support</a>
      <a href="{{ url_for('track') }}">Track ticket</a>
    </div>
  </div></nav>
  <main>
    {% with messages = get_flashed_messages(with_categories=true) %}
      {% for category, message in messages %}<div class="flash {{ category }}">{{ message }}</div>{% endfor %}
    {% endwith %}
    {{ content | safe }}
  </main>
  <footer>Campus Help Desk · Student Support Services</footer>
</body>
</html>
"""


def render_page(content: str, title: str = "Student Support") -> str:
    return render_template_string(BASE_TEMPLATE, content=content, title=title)


# -----------------------------------------------------------------------------
# Public routes
# -----------------------------------------------------------------------------
@app.route("/")
def home():
    content = """
    <section class="hero">
      <h1>Student support, made simple.</h1>
      <p>Find answers, submit support requests, and track ticket progress from one place.</p>
    </section>
    <section class="grid" aria-label="Support services">
      <a class="card action-card" href="{{ url_for('chat') }}"><strong>AI Support Assistant</strong><span class="muted">Get quick answers about college services.</span></a>
      <a class="card action-card" href="{{ url_for('complaint') }}"><strong>Submit a Support Request</strong><span class="muted">Tell us about an issue that needs attention.</span></a>
      <a class="card action-card" href="{{ url_for('track') }}"><strong>Track Your Ticket</strong><span class="muted">Check the latest status using your ticket ID.</span></a>
      <a class="card action-card" href="{{ url_for('faq') }}"><strong>Frequently Asked Questions</strong><span class="muted">Review answers to common student questions.</span></a>
    </section>
    """
    return render_page(content, "Home")


def chatbot_reply(message: str) -> str:
    normalized = message.lower()
    knowledge_base = {
        ("hello", "hi", "hey"): "Hello. Welcome to the Campus Help Desk. How may I assist you?",
        ("attendance", "present"): "Please contact your class advisor for attendance details.",
        ("exam", "timetable", "schedule"): "Please check the official examination notice board for the latest timetable.",
        ("fees", "payment"): "For fee-related questions, please contact the Accounts Department.",
        ("library", "book"): "The library team can help with books and study materials. Please contact the librarian.",
        ("department", "hod"): "Please contact your department office or Head of Department.",
        ("leave", "permission"): "Please submit your leave request to your class advisor.",
        ("result", "marks", "grade"): "Please check the official student portal for examination results.",
        ("thank",): "You are welcome. Please contact us again if you need assistance.",
        ("help", "support"): "You can submit a support request from the Support page.",
    }
    for keywords, answer in knowledge_base.items():
        if any(keyword in normalized for keyword in keywords):
            return answer
    return "I do not have an answer for that yet. Please contact the college office or submit a support request."


@app.route("/chat", methods=["GET", "POST"])
def chat():
    question = ""
    answer = ""
    if request.method == "POST":
        question = clean_form_value("message", 300)
        if question:
            answer = chatbot_reply(question)
    content = """
    <div class="card"><h2>AI Support Assistant</h2>
      <p class="muted">Ask a question about college services.</p>
      <form method="post">
        <label for="message">Your question</label>
        <input id="message" name="message" value="{{ question }}" placeholder="Type your question" required>
        <br><br><button type="submit">Send message</button>
      </form>
      {% if answer %}<div class="ticket"><strong>You:</strong> {{ question }}<br><br><strong>Assistant:</strong> {{ answer }}</div>{% endif %}
    </div>
    """
    return render_page(render_template_string(content, question=question, answer=answer), "Assistant")


@app.route("/complaint", methods=["GET", "POST"])
def complaint():
    if request.method == "POST":
        name = clean_form_value("name", 100)
        department = clean_form_value("department", 40)
        subject = clean_form_value("subject", 150)
        message = clean_form_value("message", 2000)

        if not all((name, department, subject, message)) or department not in DEPARTMENTS:
            flash("Please complete all fields with valid information.", "error")
        else:
            with closing(get_db()) as connection:
                cursor = connection.execute(
                    "INSERT INTO complaints (name, department, subject, message) VALUES (?, ?, ?, ?)",
                    (name, department, subject, message),
                )
                ticket_id = cursor.lastrowid
                connection.commit()
            flash(f"Your support request was submitted successfully. Ticket ID: {ticket_id}", "success")
            return redirect(url_for("track", ticket=ticket_id))

    content = """
    <div class="card"><h2>Submit a Support Request</h2>
      <p class="muted">Provide accurate details so the right team can respond quickly.</p>
      <form method="post">
        <label for="name">Student name</label><input id="name" name="name" maxlength="100" required>
        <label for="department">Department</label>
        <select id="department" name="department" required><option value="">Select department</option>{% for item in departments %}<option>{{ item }}</option>{% endfor %}</select>
        <label for="subject">Subject</label><input id="subject" name="subject" maxlength="150" required>
        <label for="message">Request details</label><textarea id="message" name="message" maxlength="2000" required></textarea>
        <br><br><button type="submit">Submit request</button>
      </form>
    </div>
    """
    return render_page(render_template_string(content, departments=DEPARTMENTS), "Submit request")


@app.route("/track", methods=["GET", "POST"])
def track():
    ticket_number = request.args.get("ticket", "").strip()
    result: sqlite3.Row | None = None
    searched = False
    if request.method == "POST":
        ticket_number = clean_form_value("ticket", 20)
    if ticket_number:
        searched = True
        if ticket_number.isdigit():
            with closing(get_db()) as connection:
                result = connection.execute(
                    "SELECT id, name, subject, status, created_at FROM complaints WHERE id = ?",
                    (int(ticket_number),),
                ).fetchone()
        else:
            flash("Enter a valid numeric ticket ID.", "error")

    content = """
    <div class="card"><h2>Track Your Ticket</h2>
      <form method="post"><label for="ticket">Ticket ID</label><input id="ticket" name="ticket" value="{{ ticket_number }}" required><br><br><button type="submit">Track status</button></form>
      {% if searched and result %}<div class="ticket"><strong>Ticket #{{ result['id'] }}</strong><br>Student: {{ result['name'] }}<br>Subject: {{ result['subject'] }}<br>Status: <span class="status">{{ result['status'] }}</span></div>{% elif searched %}<div class="ticket">No ticket was found with that ID.</div>{% endif %}
    </div>
    """
    return render_page(render_template_string(content, ticket_number=ticket_number, result=result, searched=searched), "Track ticket")


@app.route("/faq")
def faq():
    faqs = (
        ("How can I check attendance?", "Contact your class advisor."),
        ("Where can I find exam timetables?", "Check official college announcements."),
        ("How do I submit a support request?", "Use the Submit a Support Request page."),
        ("How do I track a request?", "Use the ticket ID shown after submission."),
        ("Who can help with fee details?", "Contact the Accounts Department."),
    )
    content = "<div class='card'><h2>Frequently Asked Questions</h2>"
    content += "".join(f"<div class='ticket'><strong>{question}</strong><br>{answer}</div>" for question, answer in faqs)
    content += "</div>"
    return render_page(content, "FAQs")


# -----------------------------------------------------------------------------
# Administrator routes
# -----------------------------------------------------------------------------
@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    if session.get("is_admin"):
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        if request.form.get("password", "") == app.config["ADMIN_PASSWORD"]:
            session["is_admin"] = True
            return redirect(url_for("admin_dashboard"))
        flash("The administrator password is incorrect.", "error")
    content = """
    <div class="card"><h2>Administrator sign in</h2><p class="muted">Authorized staff only.</p>
      <form method="post"><label for="password">Password</label><input id="password" type="password" name="password" required><br><br><button type="submit">Sign in</button></form>
    </div>
    """
    return render_page(content, "Administrator sign in")


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    complaints = fetch_all_complaints()
    content = """
    <div class="card"><h2>Administrator dashboard</h2><p class="muted">{{ complaints|length }} support request(s) received.</p>
      <a class="button secondary" href="{{ url_for('logout') }}">Sign out</a>
      {% for item in complaints %}
      <div class="ticket"><strong>Ticket #{{ item['id'] }}</strong> · <span class="status">{{ item['status'] }}</span><br>
        <strong>Student:</strong> {{ item['name'] }} · <strong>Department:</strong> {{ item['department'] }}<br>
        <strong>Subject:</strong> {{ item['subject'] }}<br><span class="muted">{{ item['message'] }}</span>
        <form method="post" action="{{ url_for('update_status', ticket_id=item['id']) }}">
          <label for="status-{{ item['id'] }}">Update status</label>
          <select id="status-{{ item['id'] }}" name="status">{% for status in statuses %}<option {% if status == item['status'] %}selected{% endif %}>{{ status }}</option>{% endfor %}</select><br><br>
          <button type="submit">Save status</button>
        </form>
      </div>
      {% else %}<p class="muted">No support requests have been submitted.</p>{% endfor %}
    </div>
    """
    return render_page(render_template_string(content, complaints=complaints, statuses=sorted(VALID_STATUSES)), "Dashboard")


@app.post("/admin/update/<int:ticket_id>")
@admin_required
def update_status(ticket_id: int):
    status = request.form.get("status", "")
    if status not in VALID_STATUSES:
        abort(400, description="Invalid ticket status.")
    with closing(get_db()) as connection:
        connection.execute("UPDATE complaints SET status = ? WHERE id = ?", (status, ticket_id))
        connection.commit()
    flash(f"Ticket #{ticket_id} was updated to {status}.", "success")
    return redirect(url_for("admin_dashboard"))


@app.get("/logout")
def logout():
    session.pop("is_admin", None)
    flash("You have been signed out.", "success")
    return redirect(url_for("home"))


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=False)
