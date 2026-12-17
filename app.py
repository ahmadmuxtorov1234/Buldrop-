import os, sqlite3, secrets
from datetime import datetime
from functools import wraps
from flask import Flask, g, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-change-me")
DB_PATH = os.environ.get("DB_PATH", "coindrop.db")
SUPPORT = "http://t.me/buldropyordam_bot"
SIGNUP_BONUS, TASK_BONUS, DAILY_BONUS = 500, 50, 50
CASES = [("Oddiy keys", 100), ("Kumush keys", 300), ("Oltin keys", 1000)]
PRIZES = [(.40, .2), (.25, .5), (.20, 1), (.10, 2), (.04, 5), (.01, 10)]
RNG = secrets.SystemRandom()
GIFT_CODES = [
    ('ODDIY-24BZQ', 0),
    ('ODDIY-SQRUV', 0),
    ('ODDIY-J4E59', 0),
    ('ODDIY-ANPYL', 0),
    ('ODDIY-2FA98', 0),
    ('KUMUSH-NJ3GP', 1),
    ('KUMUSH-VVU6T', 1),
    ('KUMUSH-XNDFH', 1),
    ('KUMUSH-GGE42', 1),
    ('KUMUSH-TNFUJ', 1),
    ('OLTIN-CMDP4', 2),
    ('OLTIN-6ZDHZ', 2),
    ('OLTIN-YEFZJ', 2),
    ('OLTIN-89Z5W', 2),
    ('OLTIN-5N4YV', 2),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,email TEXT UNIQUE,pw TEXT,coins INTEGER DEFAULT 0,admin INTEGER DEFAULT 0,blocked INTEGER DEFAULT 0,created TEXT,xp INTEGER DEFAULT 0,daily TEXT,opened INTEGER DEFAULT 0,played INTEGER DEFAULT 0,best INTEGER DEFAULT 0,last_promo TEXT);
CREATE TABLE IF NOT EXISTS hist(id INTEGER PRIMARY KEY AUTOINCREMENT,uid INTEGER,t TEXT,x TEXT);
CREATE TABLE IF NOT EXISTS promos(code TEXT PRIMARY KEY,coins INTEGER,partner INTEGER DEFAULT 0,uses INTEGER DEFAULT 0,mx INTEGER DEFAULT 100,kind TEXT DEFAULT 'coin',case_i INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS used(uid INTEGER,code TEXT,PRIMARY KEY(uid,code));
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,text TEXT);
CREATE TABLE IF NOT EXISTS subs(id INTEGER PRIMARY KEY AUTOINCREMENT,tid INTEGER,uid INTEGER,st TEXT);
"""

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close(_):
    d = g.pop("db", None)
    if d:
        d.close()

def q(sql, a=()):
    return db().execute(sql, a).fetchall()

def one(sql, a=()):
    r = q(sql, a)
    return r[0] if r else None

def run(sql, a=()):
    c = db().execute(sql, a)
    db().commit()
    return c

def now():
    return datetime.now().strftime("%d.%m.%Y %H:%M")

def log(uid, x):
    run("INSERT INTO hist(uid,t,x) VALUES(?,?,?)", (uid, now(), x))

def init():
    with sqlite3.connect(DB_PATH) as c:
        c.executescript(SCHEMA)
        if not c.execute("SELECT 1 FROM users WHERE admin=1").fetchone():
            e = os.environ.get("ADMIN_EMAIL", "admin@demo.uz").lower()
            p = os.environ.get("ADMIN_PASSWORD", "admin123")
            c.execute("INSERT INTO users(email,pw,admin,created) VALUES(?,?,1,?)", (e, generate_password_hash(p), now()))
        for tbl, col, typ in (("users", "last_promo", "TEXT"), ("promos", "kind", "TEXT DEFAULT 'coin'"), ("promos", "case_i", "INTEGER DEFAULT 0")):
            if col not in [r[1] for r in c.execute("PRAGMA table_info(%s)" % tbl)]:
                c.execute("ALTER TABLE %s ADD COLUMN %s %s" % (tbl, col, typ))
        for code, coins, partner, kind, ci in (("START100", 100, 0, "coin", 0), ("HAMKOR25", 250, 1, "coin", 0),
                                               ("KEYS100", 0, 0, "case", 0), ("KEYS300", 0, 0, "case", 1), ("KEYS1000", 0, 0, "case", 2)):
            c.execute("INSERT OR IGNORE INTO promos(code,coins,partner,uses,mx,kind,case_i) VALUES(?,?,?,0,1000,?,?)", (code, coins, partner, kind, ci))
        c.execute("UPDATE promos SET mx=10 WHERE code IN ('KEYS100','KEYS300','KEYS1000')")
        for code, ci in GIFT_CODES:
            c.execute("INSERT OR IGNORE INTO promos(code,coins,partner,uses,mx,kind,case_i) VALUES(?,0,0,0,10,'case',?)", (code, ci))
        if not c.execute("SELECT 1 FROM tasks").fetchone():
            c.execute("INSERT INTO tasks(text) VALUES('Telegram yordam botiga kirib, salom deb yozing')")
init()

def me():
    if "u" not in g:
        uid = session.get("uid")
        g.u = one("SELECT * FROM users WHERE id=?", (uid,)) if uid else None
    return g.u

@app.before_request
def csrf():
    if "t" not in session:
        session["t"] = secrets.token_hex(16)
    if request.method == "POST" and request.form.get("t") != session["t"]:
        abort(400)

@app.context_processor
def inj():
    return dict(me=me(), token=session.get("t"), SUPPORT=SUPPORT, CASES=CASES, PRIZES=PRIZES)

def login_required(f):
    @wraps(f)
    def w(*a, **k):
        u = me()
        if not u:
            return redirect(url_for("login"))
        if u["blocked"]:
            return render_template("blocked.html")
        return f(*a, **k)
    return w

def admin_required(f):
    @wraps(f)
    @login_required
    def w(*a, **k):
        if not me()["admin"]:
            abort(403)
        return f(*a, **k)
    return w

def roll(cost):
    r, a, m = RNG.random(), 0, PRIZES[0]
    for p in PRIZES:
        a += p[0]
        if r < a:
            m = p
            break
    return round(m[1] * cost)

PROMO_WAIT = 3600

def spend(n):
    u = me()
    if u["admin"]:
        return True
    return run("UPDATE users SET coins=coins-? WHERE id=? AND coins>=?", (n, u["id"], n)).rowcount == 1

def gain(uid, n):
    run("UPDATE users SET coins=coins+? WHERE id=? AND admin=0", (n, uid))

# ---------- auth ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        e = request.form.get("email", "").strip().lower()
        p = request.form.get("pw", "")
        if "@" not in e or "." not in e:
            flash("Email noto'g'ri", "err")
        elif len(p) < 6:
            flash("Parol kamida 6 belgi bo'lsin", "err")
        elif p != request.form.get("pw2"):
            flash("Parollar bir xil emas", "err")
        elif not request.form.get("ok"):
            flash("Qoidalarga rozilik bering", "err")
        elif one("SELECT 1 FROM users WHERE email=?", (e,)):
            flash("Bu email band", "err")
        else:
            c = run("INSERT INTO users(email,pw,coins,created) VALUES(?,?,?,?)", (e, generate_password_hash(p), SIGNUP_BONUS, now()))
            log(c.lastrowid, "Ro'yxatdan o'tdi, +%d bulcoin" % SIGNUP_BONUS)
            session["uid"] = c.lastrowid
            return redirect("/")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = one("SELECT * FROM users WHERE email=?", (request.form.get("email", "").strip().lower(),))
        if u and check_password_hash(u["pw"], request.form.get("pw", "")):
            session["uid"] = u["id"]
            return redirect("/")
        flash("Email yoki parol noto'g'ri", "err")
    return render_template("auth.html", mode="login")

@app.route("/logout", methods=["POST"])
def logout():
    session.pop("uid", None)
    return redirect(url_for("login"))

# ---------- user pages ----------
@app.route("/")
@login_required
def cases():
    return render_template("cases.html")

@app.route("/open/<int:i>", methods=["POST"])
@login_required
def open_case(i):
    if not 0 <= i < len(CASES):
        abort(404)
    name, cost = CASES[i]
    if not spend(cost):
        flash("Bulcoin yetarli emas", "err")
        return redirect("/")
    r, a, m = RNG.random(), 0, PRIZES[0]
    for p in PRIZES:
        a += p[0]
        if r < a:
            m = p
            break
    win = round(m[1] * cost)
    gain(me()["id"], win)
    log(me()["id"], "%s ochdi: -%d, +%d" % (name, cost, win))
    run("UPDATE users SET opened=opened+1,xp=xp+20,best=MAX(best,?) WHERE id=?", (win, me()["id"]))
    flash("%s: +%d bulcoin tushdi" % (name, win), "ok")
    return redirect("/")

@app.route("/games")
@login_required
def games():
    return render_template("games.html")

@app.route("/play/<g_>", methods=["POST"])
@login_required
def play(g_):
    try:
        bet = int(request.form.get("bet", 0))
    except ValueError:
        bet = 0
    ch = request.form.get("ch", "")
    ok = g_ in ("coin", "dice", "hilo", "upgrade", "crash")
    if ok and g_ == "upgrade":
        ok = ch in ("2", "3", "5", "10")
    if ok and g_ == "crash":
        try:
            ch = str(min(50.0, max(1.1, float(ch))))
        except ValueError:
            ok = False
    if bet < 10 or not ok:
        flash("Eng kam tikish 10 bulcoin, tanlovni tekshiring", "err")
        return redirect("/games")
    if not spend(bet):
        flash("Bulcoin yetarli emas", "err")
        return redirect("/games")
    mult = 2
    if g_ == "coin":
        x = RNG.choice(["gerb", "raqam"])
        win, t = x == ch, "Tushdi: " + x
    elif g_ == "dice":
        x = RNG.randint(1, 6)
        win, mult, t = str(x) == ch, 5, "Kubik: %d" % x
    elif g_ == "hilo":
        x = RNG.randint(1, 100)
        win, t = (x > 50 if ch == "hi" else x < 50 if ch == "lo" else False), "Son: %d" % x
    elif g_ == "upgrade":
        mult = int(ch)
        win, t = RNG.random() < 1.0 / mult, "Upgrade x%d" % mult
    else:
        mult = float(ch)
        cp = round(min(100.0, 1.0 / (1.0 - RNG.random())), 2)
        win, t = cp >= mult, "Crash: x%.2f (siz x%.2f)" % (cp, mult)
    pay = int(bet * mult) if win else 0
    gain(me()["id"], pay)
    log(me()["id"], "%s: tikish %d, %s" % (g_, bet, "yutdi +%d" % pay if win else "yutqazdi"))
    run("UPDATE users SET played=played+1,xp=xp+5 WHERE id=?", (me()["id"],))
    flash("%s. %s" % (t, "Yutdingiz +%d" % pay if win else "Yutqazdingiz"), "ok" if win else "err")
    return redirect("/games")

@app.route("/tasks")
@login_required
def tasks():
    u = me()["id"]
    rows = q("SELECT t.id,t.text,(SELECT st FROM subs s WHERE s.tid=t.id AND s.uid=? AND s.st IN('p','y') ORDER BY id DESC LIMIT 1) AS st FROM tasks t", (u,))
    return render_template("tasks.html", rows=rows)

@app.route("/tasks/done/<int:t>", methods=["POST"])
@login_required
def task_done(t):
    u = me()["id"]
    if one("SELECT 1 FROM tasks WHERE id=?", (t,)) and not one("SELECT 1 FROM subs WHERE tid=? AND uid=? AND st IN('p','y')", (t, u)):
        run("INSERT INTO subs(tid,uid,st) VALUES(?,?,'p')", (t, u))
        log(u, "Vazifani bajardim deb yubordi")
        flash("Yuborildi, admin tekshiradi", "ok")
    return redirect("/tasks")

def promo_wait(u):
    if u["admin"] or not u["last_promo"]:
        return 0
    left = PROMO_WAIT - (datetime.now() - datetime.fromisoformat(u["last_promo"])).total_seconds()
    return max(0, int(left))

@app.route("/promo", methods=["GET", "POST"])
@login_required
def promo():
    u = me()
    if request.method == "POST":
        w = promo_wait(u)
        c = request.form.get("code", "").strip().upper()
        p = one("SELECT * FROM promos WHERE code=?", (c,))
        if w:
            flash("Har soatda bitta promokod kiritiladi. Yana %d daqiqadan keyin urinib ko'ring" % (w // 60 + 1), "err")
        elif not p:
            flash("Kod topilmadi", "err")
        elif one("SELECT 1 FROM used WHERE uid=? AND code=?", (u["id"], c)):
            flash("Bu kodni ishlatgansiz", "err")
        elif p["uses"] >= p["mx"]:
            flash("Kod limiti tugagan", "err")
        else:
            run("INSERT INTO used VALUES(?,?)", (u["id"], c))
            run("UPDATE promos SET uses=uses+1 WHERE code=?", (c,))
            run("UPDATE users SET last_promo=? WHERE id=?", (datetime.now().isoformat(), u["id"]))
            if p["kind"] == "case":
                name, cost = CASES[p["case_i"]]
                win = roll(cost)
                gain(u["id"], win)
                run("UPDATE users SET opened=opened+1,xp=xp+20,best=MAX(best,?) WHERE id=?", (win, u["id"]))
                log(u["id"], "Promokod %s: bepul %s, +%d" % (c, name, win))
                flash("Bepul %s ochildi: +%d bulcoin tushdi" % (name, win), "ok")
            else:
                gain(u["id"], p["coins"])
                log(u["id"], "Promokod %s: +%d" % (c, p["coins"]))
                flash("Qabul qilindi: +%d bulcoin" % p["coins"], "ok")
        return redirect("/promo")
    return render_template("promo.html", wait=promo_wait(u) // 60 + (1 if promo_wait(u) % 60 else 0))

@app.route("/help")
@login_required
def help_():
    return render_template("help.html")

# ---------- extra pages ----------
@app.route("/top")
@login_required
def top():
    best = q("SELECT id,email,best FROM users WHERE admin=0 AND best>0 ORDER BY best DESC LIMIT 20")
    rich = q("SELECT id,email,coins FROM users WHERE admin=0 ORDER BY coins DESC LIMIT 20")
    return render_template("top.html", best=best, rich=rich)

@app.route("/bonus")
@login_required
def bonus():
    can = me()["daily"] != datetime.now().strftime("%Y-%m-%d")
    return render_template("bonus.html", can=can, DAILY_BONUS=DAILY_BONUS)

@app.route("/daily", methods=["POST"])
@login_required
def daily():
    u, today = me(), datetime.now().strftime("%Y-%m-%d")
    if u["daily"] == today:
        flash("Bugungi bonusni olgansiz, ertaga qaytib keling", "err")
    else:
        run("UPDATE users SET daily=?,xp=xp+10 WHERE id=?", (today, u["id"]))
        gain(u["id"], DAILY_BONUS)
        log(u["id"], "Kunlik bonus +%d" % DAILY_BONUS)
        flash("Kunlik bonus: +%d bulcoin" % DAILY_BONUS, "ok")
    return redirect("/bonus")

@app.route("/profile")
@login_required
def profile():
    u = me()
    return render_template("profile.html", level=u["xp"] // 200 + 1, xp=u["xp"] % 200,
                           hist=q("SELECT * FROM hist WHERE uid=? ORDER BY id DESC LIMIT 15", (u["id"],)))

# ---------- admin ----------
@app.route("/admin")
@admin_required
def admin():
    s = dict(
        n=one("SELECT COUNT(*) c FROM users WHERE admin=0")["c"],
        coins=one("SELECT COALESCE(SUM(coins),0) c FROM users WHERE admin=0")["c"],
        blocked=one("SELECT COUNT(*) c FROM users WHERE blocked=1")["c"],
        pend=one("SELECT COUNT(*) c FROM subs WHERE st='p'")["c"])
    us = q("SELECT * FROM users WHERE admin=0 ORDER BY id DESC")
    return render_template("admin.html", s=s, users=us)

@app.route("/admin/user")
@admin_required
def admin_find():
    try:
        i = int(request.args.get("id", ""))
    except ValueError:
        return redirect("/admin")
    return redirect("/admin/user/%d" % i)

@app.route("/admin/user/<int:i>")
@admin_required
def admin_user(i):
    u = one("SELECT * FROM users WHERE id=? AND admin=0", (i,))
    if not u:
        flash("ID topilmadi", "err")
        return redirect("/admin")
    return render_template("admin_user.html", u=u, hist=q("SELECT * FROM hist WHERE uid=? ORDER BY id DESC LIMIT 300", (i,)))

@app.route("/admin/user/<int:i>/give", methods=["POST"])
@admin_required
def admin_give(i):
    try:
        n = int(request.form.get("n", 0))
    except ValueError:
        n = 0
    if n:
        run("UPDATE users SET coins=MAX(0,coins+?) WHERE id=? AND admin=0", (n, i))
        log(i, "Admin: %+d bulcoin" % n)
    return redirect("/admin/user/%d" % i)

@app.route("/admin/user/<int:i>/block", methods=["POST"])
@admin_required
def admin_block(i):
    u = one("SELECT blocked FROM users WHERE id=? AND admin=0", (i,))
    if u:
        run("UPDATE users SET blocked=? WHERE id=?", (0 if u["blocked"] else 1, i))
        log(i, "Admin blokdan chiqardi" if u["blocked"] else "Admin blokladi")
    return redirect("/admin/user/%d" % i)

@app.route("/admin/promos", methods=["GET", "POST"])
@admin_required
def admin_promos():
    if request.method == "POST":
        c = request.form.get("code", "").strip().upper() or secrets.token_hex(3).upper()
        kind = "case" if request.form.get("kind") == "case" else "coin"
        try:
            n, mx = int(request.form.get("coins") or 0), int(request.form.get("mx", 100))
            ci = int(request.form.get("case_i", 0))
        except ValueError:
            n = mx = ci = -1
        if mx <= 0 or (kind == "coin" and n <= 0) or not 0 <= ci < len(CASES):
            flash("Qiymatlarni to'g'ri kiriting", "err")
        elif one("SELECT 1 FROM promos WHERE code=?", (c,)):
            flash("Bunday kod bor", "err")
        else:
            run("INSERT INTO promos(code,coins,partner,uses,mx,kind,case_i) VALUES(?,?,?,0,?,?,?)",
                (c, n if kind == "coin" else 0, 1 if request.form.get("partner") else 0, mx, kind, ci))
            flash("Yaratildi: " + c, "ok")
        return redirect("/admin/promos")
    return render_template("admin_promos.html", rows=q("SELECT * FROM promos"))

@app.route("/admin/promos/case", methods=["POST"])
@admin_required
def admin_case_promo():
    try:
        ci, mx, n = int(request.form.get("case_i", -1)), int(request.form.get("mx", 10)), int(request.form.get("count", 1))
    except ValueError:
        ci = mx = n = -1
    custom = request.form.get("code", "").strip().upper()
    if not 0 <= ci < len(CASES) or mx <= 0 or not 1 <= n <= 50:
        flash("Qiymatlarni to'g'ri kiriting (kodlar soni 1 dan 50 gacha)", "err")
        return redirect("/admin/promos")
    made = []
    for _ in range(n):
        c = custom if custom and n == 1 else CASES[ci][0].split()[0].upper() + "-" + secrets.token_hex(3).upper()
        if one("SELECT 1 FROM promos WHERE code=?", (c,)):
            flash("Bunday kod bor: " + c, "err")
            continue
        run("INSERT INTO promos(code,coins,partner,uses,mx,kind,case_i) VALUES(?,0,0,0,?,'case',?)", (c, mx, ci))
        made.append(c)
    if made:
        flash("%s uchun yaratildi (har biri %d kishilik): %s" % (CASES[ci][0], mx, ", ".join(made)), "ok")
    return redirect("/admin/promos")

@app.route("/admin/promos/del/<code>", methods=["POST"])
@admin_required
def admin_promo_del(code):
    run("DELETE FROM promos WHERE code=?", (code,))
    return redirect("/admin/promos")

@app.route("/admin/tasks", methods=["GET", "POST"])
@admin_required
def admin_tasks():
    if request.method == "POST":
        t = request.form.get("text", "").strip()
        if t:
            run("INSERT INTO tasks(text) VALUES(?)", (t,))
        return redirect("/admin/tasks")
    pend = q("SELECT s.id,s.uid,t.text FROM subs s JOIN tasks t ON t.id=s.tid WHERE s.st='p'")
    return render_template("admin_tasks.html", rows=q("SELECT * FROM tasks"), pend=pend)

@app.route("/admin/tasks/del/<int:i>", methods=["POST"])
@admin_required
def admin_task_del(i):
    run("DELETE FROM tasks WHERE id=?", (i,))
    return redirect("/admin/tasks")

@app.route("/admin/subs/<int:i>/<r>", methods=["POST"])
@admin_required
def admin_sub(i, r):
    s = one("SELECT * FROM subs WHERE id=? AND st='p'", (i,))
    if s and r in ("y", "n"):
        run("UPDATE subs SET st=? WHERE id=?", (r, i))
        if r == "y":
            gain(s["uid"], TASK_BONUS)
            log(s["uid"], "Vazifa tasdiqlandi +%d" % TASK_BONUS)
        else:
            log(s["uid"], "Vazifa rad etildi")
    return redirect("/admin/tasks")

if __name__ == "__main__":
    app.run(debug=False)
