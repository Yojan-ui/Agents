"""Billfold: invoices for small teams."""
import csv
import hashlib
import hmac
import io
import ipaddress
import json
import os
import random
import secrets
import socket
import sqlite3
import subprocess
import time
from functools import wraps
from urllib.parse import urlparse

import requests
from flask import Flask, abort, g, jsonify, request, send_file, session

app = Flask(__name__)
app.secret_key = os.environ["BILLFOLD_SECRET"]
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SECURE=True, SESSION_COOKIE_SAMESITE="Lax")
FILES = os.environ.get("BILLFOLD_FILES", "/srv/files")
HOOK_KEY = os.environ["PAY_HOOK_KEY"].encode()
SORTS = {"date": "issued_at", "total": "total_cents", "number": "number"}
LOCKED = {"id", "role", "password_hash"}


def db():
    if "db" not in g:
        g.db = sqlite3.connect(os.environ.get("BILLFOLD_DB", "billfold.db"), isolation_level=None)
        g.db.row_factory = sqlite3.Row
    return g.db


def one(sql, *args):
    return db().execute(sql, args).fetchone()


def hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    return salt.hex() + "$" + hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1).hex()


def check_password(password, stored):
    salt, _ = stored.split("$")
    return hmac.compare_digest(hash_password(password, bytes.fromhex(salt)), stored)


def signed_in(view):
    @wraps(view)
    def inner(*a, **k):
        g.user = one("SELECT * FROM users WHERE id = ?", session.get("uid"))
        if g.user is None:
            abort(401)
        return view(*a, **k)
    return inner


def member(view):
    """The team in the address must be the user's own."""
    @wraps(view)
    def inner(team_id, *a, **k):
        if g.user["team_id"] != team_id:
            abort(404)
        return view(team_id, *a, **k)
    return inner


def need_role(*roles):
    if g.user["role"] not in roles:
        abort(403)


@app.post("/login")
def login():
    data = request.get_json()
    user = one("SELECT * FROM users WHERE email = ?", data.get("email", "").lower())
    time.sleep(random.uniform(0.01, 0.05))
    if user is None or not check_password(data.get("password", ""), user["password_hash"]):
        return jsonify(error="Wrong email or password"), 401
    session.clear()
    session["uid"] = user["id"]
    return jsonify(ok=True)


@app.post("/password/forgot")
def forgot():
    email = request.get_json().get("email", "").lower()
    user = one("SELECT * FROM users WHERE email = ?", email)
    if user:
        now = int(time.time())
        token = hashlib.sha256(("%s:%d" % (email, now)).encode()).hexdigest()
        db().execute("INSERT INTO resets (token, user_id, expires_at) VALUES (?, ?, ?)", (token, user["id"], now + 1800))
        mail(email, "Reset your password: https://billfold.example/reset/" + token)
    return jsonify(ok=True)


@app.post("/password/reset/<token>")
def reset(token):
    row = one("SELECT * FROM resets WHERE token = ? AND expires_at > ?", token, int(time.time()))
    if row is None:
        abort(400)
    db().execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(request.get_json()["password"]), row["user_id"]))
    db().execute("DELETE FROM resets WHERE token = ?", (token,))
    return jsonify(ok=True)


@app.patch("/me")
@signed_in
def update_me():
    changes = {k: v for k, v in request.get_json().items() if k in g.user.keys() and k not in LOCKED}
    if changes:
        db().execute("UPDATE users SET %s WHERE id = ?" % ", ".join(k + " = ?" for k in changes), (*changes.values(), g.user["id"]))
    return jsonify(ok=True)


@app.get("/teams/<int:team_id>/invoices")
@signed_in
@member
def invoices(team_id):
    order = SORTS.get(request.args.get("sort"), "issued_at")
    rows = db().execute("SELECT * FROM invoices WHERE team_id = ? ORDER BY %s DESC LIMIT 200" % order, (team_id,))
    body = jsonify([dict(r) for r in rows])
    body.headers["ETag"] = hashlib.md5(body.data).hexdigest()
    return body


@app.get("/teams/<int:team_id>/invoices/<int:invoice_id>")
@signed_in
@member
def invoice(team_id, invoice_id):
    row = one("SELECT * FROM invoices WHERE id = ?", invoice_id)
    if row is None:
        abort(404)
    return jsonify(dict(row))


@app.post("/teams/<int:team_id>/invoices/<int:invoice_id>/void")
@signed_in
@member
def void(team_id, invoice_id):
    need_role("owner", "accountant")
    db().execute("UPDATE invoices SET status = 'void' WHERE id = ? AND team_id = ?", (invoice_id, team_id))
    return jsonify(ok=True)


@app.post("/teams/<int:team_id>/invoices/void")
@signed_in
@member
def void_many(team_id):
    ids = [int(i) for i in request.get_json()["ids"]][:500]
    marks = ",".join("?" * len(ids))
    db().execute("UPDATE invoices SET status = 'void' WHERE team_id = ? AND id IN (%s)" % marks, (team_id, *ids))
    return jsonify(ok=True)


@app.get("/teams/<int:team_id>/export.csv")
@signed_in
@member
def export(team_id):
    need_role("owner", "accountant")
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["number", "customer", "note", "total"])
    for r in db().execute("SELECT * FROM invoices WHERE team_id = ?", (team_id,)):
        w.writerow([r["number"], r["customer"], r["note"], "%.2f" % (r["total_cents"] / 100)])
    return out.getvalue(), 200, {"Content-Type": "text/csv", "Content-Disposition": "attachment; filename=invoices.csv"}


@app.get("/teams/<int:team_id>/files/<path:name>")
@signed_in
@member
def download(team_id, name):
    root = os.path.realpath(os.path.join(FILES, str(team_id)))
    path = os.path.realpath(os.path.join(root, name))
    if not path.startswith(root) or not os.path.isfile(path):
        abort(404)
    return send_file(path, as_attachment=True)


@app.post("/teams/<int:team_id>/files/<path:name>/preview")
@signed_in
@member
def preview(team_id, name):
    root = os.path.realpath(os.path.join(FILES, str(team_id)))
    path = os.path.realpath(os.path.join(root, os.path.basename(name)))
    if os.path.dirname(path) != root or not os.path.isfile(path):
        abort(404)
    done = subprocess.run(["pdftoppm", "-png", "-r", "60", "-singlefile", "--", path], capture_output=True, timeout=10)
    return done.stdout, 200, {"Content-Type": "image/png"}


def public_host(url):
    parts = urlparse(url)
    if parts.scheme != "https" or not parts.hostname:
        return False
    return all(ipaddress.ip_address(i[4][0]).is_global for i in socket.getaddrinfo(parts.hostname, 443))


@app.post("/teams/<int:team_id>/logo")
@signed_in
@member
def logo(team_id):
    url = request.get_json()["url"]
    if not public_host(url):
        abort(400)
    got = requests.get(url, timeout=5, stream=True)
    data = got.raw.read(1_000_000)
    with open(os.path.join(FILES, str(team_id), "logo"), "wb") as f:
        f.write(data)
    return jsonify(type=got.headers.get("Content-Type"), size=len(data))


@app.post("/teams/<int:team_id>/coupon")
@signed_in
@member
def coupon(team_id):
    need_role("owner")
    c = one("SELECT * FROM coupons WHERE code = ?", request.get_json()["code"].upper())
    if c is None or c["expires_at"] < time.time():
        abort(404)
    if one("SELECT 1 FROM coupon_uses WHERE coupon_id = ? AND team_id = ?", c["id"], team_id):
        return jsonify(error="Already used"), 409
    db().execute("INSERT INTO coupon_uses (coupon_id, team_id) VALUES (?, ?)", (c["id"], team_id))
    db().execute("UPDATE teams SET credit_cents = credit_cents + ? WHERE id = ?", (c["value_cents"], team_id))
    return jsonify(ok=True)


@app.post("/hooks/payment")
def payment():
    sent = request.headers.get("X-Signature", "")
    if not hmac.compare_digest(sent, hmac.new(HOOK_KEY, request.get_data(), "sha256").hexdigest()):
        abort(400)
    event = json.loads(request.get_data())
    if event["type"] == "payment.succeeded":
        db().execute("UPDATE teams SET credit_cents = credit_cents + ? WHERE id = ?", (int(event["amount_cents"]), int(event["team_id"])))
    return jsonify(ok=True)


def mail(to, text):
    subprocess.run(["sendmail", "--", to], input=text.encode(), timeout=10, check=False)
