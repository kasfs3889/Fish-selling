import os, sqlite3, secrets
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash
from markupsafe import Markup

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
DATABASE = os.environ.get("DATABASE_PATH", "cms.db")

def db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS pages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL, slug TEXT NOT NULL UNIQUE,
            content TEXT NOT NULL DEFAULT '', published INTEGER NOT NULL DEFAULT 1
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY, value TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS snippets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, code TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 0
        )""")
        defaults = {
            "site_name": "My Custom Website",
            "accent": "#635bff",
            "custom_css": "",
            "header_text": "Welcome to my website"
        }
        for key, value in defaults.items():
            con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (key,value))
        count = con.execute("SELECT COUNT(*) FROM pages").fetchone()[0]
        if count == 0:
            con.execute("INSERT INTO pages(title,slug,content,published) VALUES(?,?,?,1)",
                        ("Home", "home", "<h1>Welcome!</h1><p>Edit this page from your admin dashboard.</p>"))

def setting(key, default=""):
    with db() as con:
        row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

@app.context_processor
def inject_globals():
    return {"site_name": setting("site_name", "My Custom Website"),
            "accent": setting("accent", "#635bff"),
            "custom_css": setting("custom_css", "")}

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper

@app.route("/")
def index():
    return redirect(url_for("page", slug="home"))

@app.route("/p/<slug>")
def page(slug):
    with db() as con:
        item = con.execute("SELECT * FROM pages WHERE slug=? AND published=1", (slug,)).fetchone()
        snippets = con.execute("SELECT code FROM snippets WHERE enabled=1").fetchall()
    if not item:
        abort(404)
    return render_template("page.html", page=item, snippets=snippets)

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = os.environ.get("ADMIN_USERNAME", "admin")
        password_hash = os.environ.get("ADMIN_PASSWORD_HASH")
        password = os.environ.get("ADMIN_PASSWORD", "")
        valid_password = check_password_hash(password_hash, request.form.get("password","")) if password_hash else (
            bool(password) and secrets.compare_digest(request.form.get("password",""), password))
        if request.form.get("username","") == username and valid_password:
            session.clear()
            session["admin"] = True
            session.permanent = True
            return redirect(request.args.get("next") or url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")

@app.route("/logout", methods=["POST"])
@admin_required
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/admin")
@admin_required
def dashboard():
    with db() as con:
        pages = con.execute("SELECT * FROM pages ORDER BY id DESC").fetchall()
        snippets = con.execute("SELECT * FROM snippets ORDER BY id DESC").fetchall()
    return render_template("admin.html", pages=pages, snippets=snippets)

@app.route("/admin/pages/new", methods=["GET","POST"])
@app.route("/admin/pages/<int:page_id>/edit", methods=["GET","POST"])
@admin_required
def edit_page(page_id=None):
    with db() as con:
        item = con.execute("SELECT * FROM pages WHERE id=?", (page_id,)).fetchone() if page_id else None
    if page_id and not item:
        abort(404)
    if request.method == "POST":
        title = request.form.get("title","").strip()
        slug = request.form.get("slug","").strip().lower()
        content = request.form.get("content","")
        published = 1 if request.form.get("published") else 0
        if not title or not slug or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in slug):
            flash("Title aur valid slug zaroori hain. Slug mein a-z, 0-9 aur hyphen use karo.", "error")
            return render_template("page_edit.html", item=item)
        try:
            with db() as con:
                if page_id:
                    con.execute("UPDATE pages SET title=?,slug=?,content=?,published=? WHERE id=?",
                                (title,slug,content,published,page_id))
                else:
                    con.execute("INSERT INTO pages(title,slug,content,published) VALUES(?,?,?,?)",
                                (title,slug,content,published))
            flash("Page saved.", "success")
            return redirect(url_for("dashboard"))
        except sqlite3.IntegrityError:
            flash("Ye slug pehle se use ho raha hai.", "error")
    return render_template("page_edit.html", item=item)

@app.route("/admin/pages/<int:page_id>/delete", methods=["POST"])
@admin_required
def delete_page(page_id):
    with db() as con:
        con.execute("DELETE FROM pages WHERE id=?", (page_id,))
    flash("Page deleted.", "success")
    return redirect(url_for("dashboard"))

@app.route("/admin/settings", methods=["GET","POST"])
@admin_required
def settings():
    if request.method == "POST":
        values = {
            "site_name": request.form.get("site_name","My Website")[:80],
            "accent": request.form.get("accent","#635bff"),
            "header_text": request.form.get("header_text","")[:160],
            "custom_css": request.form.get("custom_css","")[:20000]
        }
        if not (len(values["accent"]) == 7 and values["accent"].startswith("#")):
            values["accent"] = "#635bff"
        with db() as con:
            for key,value in values.items():
                con.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key,value))
        flash("Settings saved.", "success")
        return redirect(url_for("settings"))
    return render_template("settings.html",
        site_name=setting("site_name"), accent=setting("accent"),
        header_text=setting("header_text"), custom_css=setting("custom_css"))

@app.route("/admin/snippets/new", methods=["GET","POST"])
@app.route("/admin/snippets/<int:snippet_id>/edit", methods=["GET","POST"])
@admin_required
def edit_snippet(snippet_id=None):
    with db() as con:
        item = con.execute("SELECT * FROM snippets WHERE id=?", (snippet_id,)).fetchone() if snippet_id else None
    if snippet_id and not item:
        abort(404)
    if request.method == "POST":
        name = request.form.get("name","").strip()
        code = request.form.get("code","")
        enabled = 1 if request.form.get("enabled") else 0
        if not name:
            flash("Snippet name required.", "error")
            return render_template("snippet_edit.html", item=item)
        with db() as con:
            if snippet_id:
                con.execute("UPDATE snippets SET name=?,code=?,enabled=? WHERE id=?", (name,code,enabled,snippet_id))
            else:
                con.execute("INSERT INTO snippets(name,code,enabled) VALUES(?,?,?)", (name,code,enabled))
        flash("Snippet saved.", "success")
        return redirect(url_for("dashboard"))
    return render_template("snippet_edit.html", item=item)

@app.route("/admin/snippets/<int:snippet_id>/delete", methods=["POST"])
@admin_required
def delete_snippet(snippet_id):
    with db() as con:
        con.execute("DELETE FROM snippets WHERE id=?", (snippet_id,))
    flash("Snippet deleted.", "success")
    return redirect(url_for("dashboard"))

@app.errorhandler(404)
def not_found(_):
    return render_template("404.html"), 404

init_db()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
