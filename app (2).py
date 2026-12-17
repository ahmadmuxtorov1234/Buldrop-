import os, sqlite3, secrets
from datetime import datetime
from functools import wraps
from flask import Flask, g, render_template, request, redirect, url_for, session, flash, abort
from flask import Response
from jinja2 import DictLoader
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__, static_folder=None)
TEMPLATES = {
    'admin.html': '{% extends "base.html" %}{% block c %}<h1>Admin panel</h1>{% include "admin_nav.html" %}\n<div class="grid"><div class="card"><div class="stat">{{ s.n }}</div>foydalanuvchi</div><div class="card"><div class="stat">{{ s.coins }}</div>jami bulcoin</div><div class="card"><div class="stat">{{ s.blocked }}</div>bloklangan</div><div class="card"><div class="stat">{{ s.pend }}</div>tekshiruvda</div></div>\n<div class="card" style="margin-top:14px"><form class="row" method="get" action="/admin/user"><input name="id" type="number" placeholder="ID bo\'yicha qidirish" style="max-width:240px;margin:0"><button class="p">Ochish</button></form></div>\n<div class="card tw"><table><tr><th>ID</th><th>Email</th><th>Balans</th><th>Holat</th><th>Sana</th><th></th></tr>\n{% for u in users %}<tr><td>{{ u[\'id\'] }}</td><td>{{ u[\'email\'] }}</td><td>{{ u[\'coins\'] }}</td><td>{{ \'blok\' if u[\'blocked\'] else \'faol\' }}</td><td>{{ u[\'created\'] }}</td><td><a href="/admin/user/{{ u[\'id\'] }}">Ko\'rish</a></td></tr>\n{% else %}<tr><td>Hali foydalanuvchi yo\'q</td></tr>{% endfor %}</table></div>{% endblock %}\n',
    'admin_nav.html': '<div class="row" style="margin-bottom:14px"><a class="btn" href="/admin">Foydalanuvchilar</a><a class="btn" href="/admin/promos">Promokodlar</a><a class="btn" href="/admin/tasks">Vazifalar</a></div>\n',
    'admin_promos.html': '{% extends "base.html" %}{% block c %}<h1>Promokodlar</h1>{% include "admin_nav.html" %}\n<div class="card"><h2>Keys uchun promokod</h2><p class="mut">Istalgan keysni tanlang. Kod bepul keys ochadi, har bir kodni bir hisob faqat bir marta ishlatadi.</p>\n<form method="post" action="/admin/promos/case"><input type="hidden" name="t" value="{{ token }}">\n<div class="grid"><label>Qaysi keys<select name="case_i">{% for n,c in CASES %}<option value="{{ loop.index0 }}">{{ n }} ({{ c }} bulcoin)</option>{% endfor %}</select></label>\n<label>Nechta kishi ishlata oladi<input name="mx" type="number" min="1" value="10"></label>\n<label>Nechta kod yaratilsin (1-50)<input name="count" type="number" min="1" max="50" value="1"></label>\n<label>O\'z kodingiz (ixtiyoriy, faqat 1 ta kod uchun)<input name="code" placeholder="Bo\'sh qolsa tasodifiy"></label></div>\n<button class="p">Keys promokodi yaratish</button></form></div>\n<div class="card"><h2>Bulcoin promokodi</h2><form method="post"><input type="hidden" name="t" value="{{ token }}">\n<div class="grid"><input name="code" placeholder="Kod (bo\'sh qolsa tasodifiy)"><select name="kind"><option value="coin">Bulcoin beradi</option><option value="case">Bepul keys ochadi</option></select><input name="coins" type="number" placeholder="Bulcoin (faqat bulcoin turi uchun)"><select name="case_i">{% for n,c in CASES %}<option value="{{ loop.index0 }}">{{ n }}</option>{% endfor %}</select><input name="mx" type="number" value="100" placeholder="Necha marta"></div>\n<label class="check"><input type="checkbox" name="partner"><span>Hamkor kodi</span></label><br><button class="p">Yaratish</button></form></div>\n<div class="card tw"><table><tr><th>Kod</th><th>Mukofot</th><th>Tur</th><th>Ishlatildi</th><th></th></tr>\n{% for r in rows %}<tr><td><b>{{ r[\'code\'] }}</b></td><td>{{ CASES[r[\'case_i\']][0] + \' (bepul)\' if r[\'kind\']==\'case\' else r[\'coins\'] }}</td><td>{{ \'hamkor\' if r[\'partner\'] else \'oddiy\' }}</td><td>{{ r[\'uses\'] }}/{{ r[\'mx\'] }}</td>\n<td><form method="post" action="/admin/promos/del/{{ r[\'code\'] }}"><input type="hidden" name="t" value="{{ token }}"><button class="d">O\'chirish</button></form></td></tr>{% endfor %}</table></div>{% endblock %}\n',
    'admin_tasks.html': '{% extends "base.html" %}{% block c %}<h1>Vazifalar</h1>{% include "admin_nav.html" %}\n<div class="card"><h2>Vazifa qo\'shish</h2><form method="post"><input type="hidden" name="t" value="{{ token }}"><input name="text" placeholder="Vazifa matni" required><button class="p">Qo\'shish</button></form></div>\n<div class="card"><h2>Tekshiruv kutmoqda</h2>{% for p in pend %}<div class="row" style="margin-bottom:8px"><span>ID {{ p[\'uid\'] }}: {{ p[\'text\'] }}</span>\n<form method="post" action="/admin/subs/{{ p[\'id\'] }}/y"><input type="hidden" name="t" value="{{ token }}"><button class="p">Tasdiqlash +50</button></form>\n<form method="post" action="/admin/subs/{{ p[\'id\'] }}/n"><input type="hidden" name="t" value="{{ token }}"><button class="d">Rad etish</button></form></div>{% else %}<p class="mut">Yo\'q</p>{% endfor %}</div>\n<div class="card"><h2>Barcha vazifalar</h2>{% for r in rows %}<div class="row" style="margin-bottom:8px"><span>{{ r[\'text\'] }}</span>\n<form method="post" action="/admin/tasks/del/{{ r[\'id\'] }}"><input type="hidden" name="t" value="{{ token }}"><button class="d">O\'chirish</button></form></div>{% endfor %}</div>{% endblock %}\n',
    'admin_user.html': '{% extends "base.html" %}{% block c %}<h1>ID {{ u[\'id\'] }}: {{ u[\'email\'] }}</h1>{% include "admin_nav.html" %}\n<div class="card"><p>Balans: <span class="stat">{{ u[\'coins\'] }}</span> Holat: <b>{{ \'bloklangan\' if u[\'blocked\'] else \'faol\' }}</b> Ro\'yxatdan: {{ u[\'created\'] }}</p>\n<div class="row"><form class="row" method="post" action="/admin/user/{{ u[\'id\'] }}/give"><input type="hidden" name="t" value="{{ token }}"><input name="n" type="number" placeholder="Bulcoin (minus ham mumkin)" style="width:220px;margin:0"><button class="s">Bulcoin berish</button></form>\n<form method="post" action="/admin/user/{{ u[\'id\'] }}/block"><input type="hidden" name="t" value="{{ token }}"><button class="d">{{ "Blokdan chiqarish" if u[\'blocked\'] else "Bloklash" }}</button></form></div></div>\n<div class="card tw"><h2>Tarix: keyslar, o\'yinlar, promokodlar</h2><table>{% for h in hist %}<tr><td>{{ h[\'t\'] }}</td><td>{{ h[\'x\'] }}</td></tr>{% else %}<tr><td>Bo\'sh</td></tr>{% endfor %}</table></div>{% endblock %}\n',
    'auth.html': '{% extends "base.html" %}{% block c %}\n<div class="card auth">\n{% if mode==\'register\' %}\n<h2>Ro\'yxatdan o\'tish</h2><p class="mut">Ro\'yxatdan o\'tsangiz 500 bulcoin sovg\'a qilinadi.</p>\n<form method="post"><input type="hidden" name="t" value="{{ token }}">\nEmail<input name="email" type="email" required autocomplete="email">\nParol<input name="pw" type="password" required minlength="6" autocomplete="new-password">\nParolni takrorlang<input name="pw2" type="password" required>\n<label class="check"><input type="checkbox" name="ok"><span>Qoidalarga roziman: bulcoin virtual va pulga almashtirilmaydi, men 18 yoshdan oshganman, bitta odam bitta hisob ochadi.</span></label><br>\n<button class="p" style="width:100%">Ro\'yxatdan o\'tish</button></form>\n<p class="mut">Hisobingiz bormi? <a href="/login">Kirish</a></p>\n{% else %}\n<h2>Kirish</h2>\n<form method="post"><input type="hidden" name="t" value="{{ token }}">\nEmail<input name="email" type="email" required>Parol<input name="pw" type="password" required>\n<button class="p" style="width:100%">Kirish</button></form>\n<p class="mut">Hisob yo\'qmi? <a href="/register">Ro\'yxatdan o\'tish</a></p>\n{% endif %}</div>{% endblock %}\n',
    'base.html': '<!doctype html>\n<html lang="uz"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n<title>CoinDrop</title><link rel="stylesheet" href="/static/style.css"></head>\n<body>\n<header class="top"><a class="logo" href="/">Coin<b>Drop</b></a>\n{% if me %}\n<div class="bal" style="margin-left:auto"><span class="coinb">🪙 {{ \'∞\' if me[\'admin\'] else me[\'coins\'] }}</span><a class="plus" href="/promo" aria-label="Promokod">+</a></div>\n</header>\n<nav class="tabs">\n<a href="/" class="{{ \'on\' if request.path==\'/\' }}"><b>📦</b>Keyslar</a>\n<a href="/games" class="{{ \'on\' if request.path==\'/games\' }}"><b>🎮</b>O\'yinlar</a>\n<a href="/top" class="{{ \'on\' if request.path==\'/top\' }}"><b>🏆</b>Top</a>\n<a href="/bonus" class="{{ \'on\' if request.path in (\'/bonus\',\'/tasks\',\'/promo\') }}"><b>🎁</b>Bonuslar</a>\n<a href="/profile" class="{{ \'on\' if request.path in (\'/profile\',\'/help\') or request.path.startswith(\'/admin\') }}"><b>👤</b>Profil</a>\n</nav>\n{% endif %}\n<main>\n{% with m=get_flashed_messages(with_categories=true) %}{% for c,t in m %}<div class="flash {{ c }}">{{ t }}</div>{% endfor %}{% endwith %}\n{% block c %}{% endblock %}\n</main>\n<footer>CoinDrop demo. Bulcoin virtual va pulga almashtirilmaydi. 18+</footer>\n</body></html>\n',
    'blocked.html': '{% extends "base.html" %}{% block c %}<div class="card auth"><h2>Hisob bloklangan</h2><p>Savol bo\'lsa: <a href="{{ SUPPORT }}">{{ SUPPORT }}</a></p></div>{% endblock %}\n',
    'bonus.html': '{% extends "base.html" %}{% block c %}\n<h2>Bonuslar</h2>\n<div class="grid">\n<div class="card"><h3>🎁 Kunlik bonus</h3><p class="mut">Har kuni {{ DAILY_BONUS }} bulcoin.</p>\n{% if can %}<form method="post" action="/daily"><input type="hidden" name="t" value="{{ token }}"><button class="p">Bonusni olish</button></form>{% else %}<span class="mut">Bugun olingan. Ertaga qaytib keling.</span>{% endif %}</div>\n<div class="card"><h3>🏷️ Promokod</h3><p class="mut">Kod yoki hamkor kodini kiriting.</p><a class="btn p" href="/promo">Kiritish</a></div>\n<div class="card"><h3>✅ Vazifalar</h3><p class="mut">Bajaring, 50 bulcoin oling.</p><a class="btn p" href="/tasks">Ko\'rish</a></div>\n</div>{% endblock %}\n',
    'cases.html': '{% extends "base.html" %}{% block c %}\n<div class="hero"><h1>Keys oching, bulcoin yuting</h1><p>Natija adolatli tasodifiy generator bilan aniqlanadi. Ehtimollar ochiq ko\'rsatilgan.</p></div>\n<div class="grid">\n{% for n,c in CASES %}<div class="card case"><div class="ic">{{ [\'📦\',\'🎁\',\'👑\'][loop.index0] }}</div><h2>{{ n }}</h2><div class="price">{{ c }} bulcoin</div>\n<p class="mut">{% for o,m in PRIZES %}{{ (m*c)|round|int }} ({{ (o*100)|int }}%){{ \', \' if not loop.last }}{% endfor %}</p>\n<form method="post" action="/open/{{ loop.index0 }}"><input type="hidden" name="t" value="{{ token }}"><button class="p">Ochish</button></form></div>{% endfor %}\n</div>{% endblock %}\n',
    'games.html': '{% extends "base.html" %}{% block c %}\n<div class="hero"><h1>O\'yinlar</h1><p>Faqat virtual bulcoin. Natijani tasodifiy generator beradi.</p></div>\n<div class="grid">\n<div class="card"><h2>🪙 Tanga</h2><p class="mut">Yutsangiz 2 baravar (50%)</p>\n<form method="post" action="/play/coin"><input type="hidden" name="t" value="{{ token }}">Tikish<input name="bet" type="number" min="10" value="50">\n<div class="row"><button class="p" name="ch" value="gerb">Gerb</button><button class="s" name="ch" value="raqam">Raqam</button></div></form></div>\n<div class="card"><h2>🎲 Kubik</h2><p class="mut">Son to\'g\'ri kelsa 5 baravar (1/6)</p>\n<form method="post" action="/play/dice"><input type="hidden" name="t" value="{{ token }}">Tikish<input name="bet" type="number" min="10" value="50">\nSon<select name="ch">{% for i in range(1,7) %}<option>{{ i }}</option>{% endfor %}</select><button class="p">Tashlash</button></form></div>\n<div class="card"><h2>📈 Katta yoki kichik</h2><p class="mut">1 dan 100 gacha son, 2 baravar (49%)</p>\n<form method="post" action="/play/hilo"><input type="hidden" name="t" value="{{ token }}">Tikish<input name="bet" type="number" min="10" value="50">\n<div class="row"><button class="p" name="ch" value="hi">Katta (&gt;50)</button><button class="s" name="ch" value="lo">Kichik (&lt;50)</button></div></form></div>\n<div class="card"><h2>🚀 Upgrade</h2><p class="mut">Ko\'paytirgich tanlang: x2 (50%), x3 (33%), x5 (20%), x10 (10%)</p>\n<form method="post" action="/play/upgrade"><input type="hidden" name="t" value="{{ token }}">Tikish<input name="bet" type="number" min="10" value="50">\n<select name="ch"><option value="2">x2</option><option value="3">x3</option><option value="5">x5</option><option value="10">x10</option></select><button class="p">Upgrade</button></form></div>\n<div class="card"><h2>📊 Crash</h2><p class="mut">Chiqarish koeffitsientini tanlang. Crash undan oshsa yutasiz (ehtimol 1/koeffitsient)</p>\n<form method="post" action="/play/crash"><input type="hidden" name="t" value="{{ token }}">Tikish<input name="bet" type="number" min="10" value="50">\nKoeffitsient (1.1 dan 50 gacha)<input name="ch" type="number" step="0.1" min="1.1" max="50" value="2"><button class="p">Boshlash</button></form></div>\n</div>{% endblock %}\n',
    'help.html': '{% extends "base.html" %}{% block c %}\n<h2>Yordam</h2>\n<div class="card"><p>Yordam kerak bo\'lsa yoki savolingiz bo\'lsa, shu telegramga murojaat qiling:</p><p><a class="btn p" href="{{ SUPPORT }}" target="_blank" rel="noopener">{{ SUPPORT }}</a></p></div>\n<div class="card"><h2>Qoidalar</h2><p class="mut">1) Bulcoin virtual, pulga almashtirilmaydi. 2) Bitta odam, bitta hisob. 3) Aldash va botlar uchun hisob bloklanadi. 4) Promokod har hisobga bir marta. 5) Sayt 18 yoshdan oshganlar uchun.</p></div>{% endblock %}\n',
    'profile.html': '{% extends "base.html" %}{% block c %}\n<div class="card" style="text-align:center"><div class="avatar">😎</div><h2 style="margin:0">{{ me[\'email\'] }}</h2><p class="mut">ID {{ me[\'id\'] }}</p>\n<p>{{ level }}-daraja · {{ xp }}/200 XP</p><div class="bar"><i style="width:{{ xp/2 }}%"></i></div></div>\n<div class="grid"><div class="card"><div class="stat">{{ me[\'opened\'] }}</div>ochilgan keyslar</div><div class="card"><div class="stat">{{ me[\'played\'] }}</div>o\'ynalgan o\'yinlar</div><div class="card"><div class="stat">{{ me[\'best\'] }}</div>eng yaxshi yutuq</div></div>\n<div class="card tw" style="margin-top:14px"><h3>So\'nggi harakatlar</h3><table>{% for h in hist %}<tr><td>{{ h[\'t\'] }}</td><td>{{ h[\'x\'] }}</td></tr>{% else %}<tr><td>Hali harakat yo\'q</td></tr>{% endfor %}</table></div>\n<div class="row" style="margin-top:14px"><a class="btn" href="/help">🎧 Yordam</a>{% if me[\'admin\'] %}<a class="btn p" href="/admin">Admin panel</a>{% endif %}\n<form method="post" action="/logout"><input type="hidden" name="t" value="{{ token }}"><button>Chiqish</button></form></div>{% endblock %}\n',
    'promo.html': '{% extends "base.html" %}{% block c %}\n<div class="card auth"><h2>Promokod</h2><p class="mut">Promokod yoki hamkor kodini kiriting. Bulcoin yoki bepul keys beriladi. Har soatda faqat 1 ta kod kiritiladi.</p>{% if wait %}<p class="flash err">Keyingi kod: ~{{ wait }} daqiqadan keyin</p>{% endif %}\n<form method="post"><input type="hidden" name="t" value="{{ token }}"><input name="code" placeholder="Kod" required><button class="p" style="width:100%">Qo\'llash</button></form></div>{% endblock %}\n',
    'tasks.html': '{% extends "base.html" %}{% block c %}\n<h2>Vazifalar</h2><p class="mut">Vazifani bajarib "Bajardim" ni bosing. Admin tekshirgach 50 bulcoin beriladi.</p>\n{% for r in rows %}<div class="card row" style="justify-content:space-between"><span>{{ r[\'text\'] }}</span>\n{% if r[\'st\']==\'y\' %}<span style="color:var(--ok)">Bajarilgan +50</span>{% elif r[\'st\']==\'p\' %}<span class="mut">Tekshirilmoqda...</span>\n{% else %}<form method="post" action="/tasks/done/{{ r[\'id\'] }}"><input type="hidden" name="t" value="{{ token }}"><button class="p">Bajardim</button></form>{% endif %}</div>\n{% else %}<p class="mut">Hozircha vazifa yo\'q.</p>{% endfor %}{% endblock %}\n',
    'top.html': '{% extends "base.html" %}{% block c %}\n<h2>🏆 Eng yaxshi yutuqlar</h2>\n<div class="card">{% for r in best %}<div class="rank"><span class="n">{{ loop.index }}</span><span>ID {{ r[\'id\'] }} · {{ r[\'email\'][:2] }}***</span><span class="v">{{ r[\'best\'] }}</span></div>{% else %}<p class="mut">Hali yutuq yo\'q. Birinchi bo\'ling!</p>{% endfor %}</div>\n<h2>💰 Eng boylar</h2>\n<div class="card">{% for r in rich %}<div class="rank"><span class="n">{{ loop.index }}</span><span>ID {{ r[\'id\'] }} · {{ r[\'email\'][:2] }}***</span><span class="v">{{ r[\'coins\'] }}</span></div>{% endfor %}</div>\n{% endblock %}\n',
}
CSS = ':root{--bg:#0c0c0f;--bg2:#1a1a21;--card:#15151b;--bd:#26262f;--tx:#f2f2f5;--mut:#8b8b99;--ac:#2f6bff;--ac2:#8b5cf6;--ok:#2ecc8f;--gold:#f5b83a}\n*{box-sizing:border-box}\nbody{margin:0;background:var(--bg);color:var(--tx);font:16px/1.5 \'Trebuchet MS\',system-ui,sans-serif;min-height:100vh;padding-bottom:80px}\na{color:var(--ac2)}\n.top{display:flex;align-items:center;gap:14px;flex-wrap:wrap;padding:12px 18px;background:rgba(15,18,38,.85);backdrop-filter:blur(8px);border-bottom:1px solid var(--bd);position:sticky;top:0;z-index:5}\n.logo{font:800 24px "Trebuchet MS";color:var(--tx);text-decoration:none;letter-spacing:-.5px}.logo b{color:var(--ac)}\nnav{display:flex;gap:4px;flex-wrap:wrap;flex:1}\nnav a{color:var(--mut);text-decoration:none;padding:7px 12px;border-radius:999px}\nnav a:hover,nav a.on{background:var(--card);color:var(--tx)}\n.bal{display:flex;gap:10px;align-items:center}\n.coinb{background:var(--bg2);border:1px solid var(--bd);color:var(--gold);font-weight:800;padding:6px 14px;border-radius:999px}\nmain{max-width:1000px;margin:0 auto;padding:22px 16px 50px}\nh1,h2{margin:0 0 12px;letter-spacing:-.3px}\n.hero{padding:26px;border-radius:20px;background:linear-gradient(135deg,#1c2a66,#4b2a8a 60%,#8b2a6a);margin-bottom:20px}\n.hero h1{font-size:30px}.hero p{margin:0;opacity:.9}\n.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}\n.card{background:var(--card);border:1px solid var(--bd);border-radius:16px;padding:18px;margin-bottom:14px}\n.grid .card{margin:0}\n.case{text-align:center}\n.case .ic{font-size:54px;line-height:1.2}\n.price{color:#ffb347;font-weight:800;font-size:20px}\n.mut{color:var(--mut);font-size:14px}\nbutton,.btn{font:inherit;font-weight:700;cursor:pointer;border:0;border-radius:12px;padding:10px 18px;background:var(--bg2);color:var(--tx);border:1px solid var(--bd);text-decoration:none;display:inline-block}\nbutton.p{background:var(--ac);border-color:var(--ac);color:#fff}button.p:hover{filter:brightness(1.1)}\nbutton.s{background:var(--ac2);border-color:var(--ac2);color:#0f1226}\nbutton.d{background:#d64545;border-color:#d64545;color:#fff}\ninput,select{font:inherit;width:100%;padding:10px 12px;border:1px solid var(--bd);border-radius:12px;background:var(--bg);color:var(--tx);margin:4px 0 12px}\ninput:focus-visible,button:focus-visible,a:focus-visible,select:focus-visible{outline:3px solid var(--ac);outline-offset:2px}\n.check{display:flex;gap:8px;align-items:flex-start;font-size:14px;color:var(--mut)}.check input{width:auto;margin-top:5px}\n.flash{padding:12px 16px;border-radius:12px;margin-bottom:14px;font-weight:700}\n.flash.ok{background:rgba(46,204,143,.15);border:1px solid var(--ok);color:var(--ok)}\n.flash.err{background:rgba(255,107,74,.15);border:1px solid var(--ac);color:#ffa38f}\n.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}\n.tw{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--bd);white-space:nowrap}th{color:var(--mut)}\n.stat{font:800 32px "Trebuchet MS";color:#ffb347}\n.auth{max-width:440px;margin:30px auto}\nfooter{text-align:center;color:var(--mut);font-size:13px;padding:20px}\n@media (max-width:600px){.hero h1{font-size:24px}}\n\nbutton.p{background:var(--ac);border-color:var(--ac)}\n.plus{background:var(--ac);color:#fff;border-radius:10px;padding:6px 12px;text-decoration:none;font-weight:800}\n.tabs{position:fixed;left:0;right:0;bottom:0;display:flex;justify-content:space-around;background:#101015;border-top:1px solid var(--bd);padding:8px 4px calc(8px + env(safe-area-inset-bottom,0px));z-index:9}\n.tabs a{color:var(--mut);text-decoration:none;font-size:12px;text-align:center;flex:1;padding:4px}\n.tabs a b{display:block;font-size:22px;font-weight:400;line-height:1.1}\n.tabs a.on{color:var(--tx)}\n.bar{height:10px;background:var(--bg2);border-radius:99px;overflow:hidden}.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--ac),var(--ac2))}\n.rank{display:flex;gap:10px;align-items:center;padding:9px 0;border-bottom:1px solid var(--bd)}.rank .n{width:28px;color:var(--mut)}.rank .v{margin-left:auto;color:var(--gold);font-weight:800}\n.avatar{width:84px;height:84px;border-radius:50%;background:linear-gradient(135deg,var(--ac2),var(--ac));display:grid;place-items:center;font-size:36px;margin:0 auto 8px}\n'
app.jinja_env.loader = DictLoader(TEMPLATES)

@app.route("/static/style.css")
def style():
    return Response(CSS, mimetype="text/css")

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
