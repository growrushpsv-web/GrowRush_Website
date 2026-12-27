
import os
import hmac
import secrets
from datetime import datetime, timezone
from functools import wraps

import psycopg
from psycopg.rows import dict_row
from flask import (
    Flask, render_template, request, jsonify,
    redirect, url_for, session, abort
)

app = Flask(__name__)

app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_SAMESITE="Lax"
)

DATABASE_URL = os.getenv("DATABASE_URL")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

_db_initialized = False


def get_db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL belum dikonfigurasi")

    return psycopg.connect(
        DATABASE_URL,
        sslmode="require",
        row_factory=dict_row
    )


def init_db():
    global _db_initialized

    if _db_initialized:
        return

    conn = get_db()

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id BIGSERIAL PRIMARY KEY,
                username VARCHAR(40) NOT NULL,
                category VARCHAR(100) NOT NULL,
                message TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS players (
                id BIGSERIAL PRIMARY KEY,
                username VARCHAR(40) UNIQUE NOT NULL,
                created_at TIMESTAMPTZ NOT NULL
            )
        """)

        conn.commit()
        _db_initialized = True
    finally:
        conn.close()


@app.before_request
def prepare_database():
    init_db()


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)

    return session["csrf_token"]


@app.context_processor
def inject_csrf():
    return {"csrf_token": csrf_token}


def check_csrf():
    token = request.form.get("csrf_token", "")

    if not hmac.compare_digest(
        token,
        session.get("csrf_token", "")
    ):
        abort(403)


def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin_login"))

        return func(*args, **kwargs)

    return wrapper


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/stats")
def stats():
    conn = get_db()

    try:
        players = conn.execute(
            "SELECT COUNT(*) AS total FROM players"
        ).fetchone()["total"]

        reports = conn.execute(
            "SELECT COUNT(*) AS total FROM reports"
        ).fetchone()["total"]

        return jsonify({
            "players": players,
            "reports": reports,
            "status": "Online"
        })
    finally:
        conn.close()


@app.route("/api/players", methods=["GET"])
def get_players():
    conn = get_db()

    try:
        players = conn.execute("""
            SELECT username, created_at
            FROM players
            ORDER BY id DESC
        """).fetchall()

        return jsonify([
            {
                "username": p["username"],
                "created_at": p["created_at"].isoformat()
            }
            for p in players
        ])
    finally:
        conn.close()


@app.route("/api/players", methods=["POST"])
def add_player():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "").strip()

    if not username or len(username) > 40:
        return jsonify({"error": "Username tidak valid"}), 400

    conn = get_db()

    try:
        conn.execute("""
            INSERT INTO players (username, created_at)
            VALUES (%s, %s)
        """, (username, datetime.now(timezone.utc)))

        conn.commit()
        return jsonify({"success": True})

    except psycopg.errors.UniqueViolation:
        conn.rollback()
        return jsonify({"error": "Username sudah terdaftar"}), 409

    finally:
        conn.close()


@app.route("/api/report", methods=["POST"])
def submit_report():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "").strip()
    category = data.get("category", "").strip()
    message = data.get("message", "").strip()

    if not username or not category or not message:
        return jsonify({"error": "Semua kolom wajib diisi"}), 400

    if len(username) > 40 or len(message) > 2000:
        return jsonify({"error": "Input terlalu panjang"}), 400

    conn = get_db()

    try:
        conn.execute("""
            INSERT INTO reports
            (username, category, message, created_at)
            VALUES (%s, %s, %s, %s)
        """, (
            username,
            category,
            message,
            datetime.now(timezone.utc)
        ))

        conn.commit()
        return jsonify({"success": True})

    finally:
        conn.close()


# =========================
# ADMIN LOGIN
# =========================

@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    if session.get("is_admin"):
        return redirect(url_for("admin_dashboard"))

    error = None

    if request.method == "POST":
        check_csrf()

        username = request.form.get("username", "")
        password = request.form.get("password", "")

        valid_username = (
            ADMIN_USERNAME and
            hmac.compare_digest(username, ADMIN_USERNAME)
        )

        valid_password = (
            ADMIN_PASSWORD and
            hmac.compare_digest(password, ADMIN_PASSWORD)
        )

        if valid_username and valid_password:
            session.clear()
            session["is_admin"] = True
            session["csrf_token"] = secrets.token_urlsafe(32)

            return redirect(url_for("admin_dashboard"))

        error = "Username atau password salah."

    return render_template("admin.html", error=error)


# =========================
# ADMIN DASHBOARD
# =========================

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    conn = get_db()

    try:
        players = conn.execute("""
            SELECT id, username, created_at
            FROM players
            ORDER BY id DESC
        """).fetchall()

        reports = conn.execute("""
            SELECT id, username, category, message, created_at
            FROM reports
            ORDER BY id DESC
        """).fetchall()

        return render_template(
            "admin.html",
            logged_in=True,
            players=players,
            reports=reports,
            error=None
        )

    finally:
        conn.close()


@app.route("/admin/delete-player/<int:player_id>", methods=["POST"])
@admin_required
def delete_player(player_id):
    check_csrf()

    conn = get_db()

    try:
        conn.execute(
            "DELETE FROM players WHERE id = %s",
            (player_id,)
        )
        conn.commit()
    finally:
        conn.close()

    return redirect(url_for("admin_dashboard"))


@app.route("/admin/delete-report/<int:report_id>", methods=["POST"])
@admin_required
def delete_report(report_id):
    check_csrf()

    conn = get_db()

    try:
        conn.execute(
            "DELETE FROM reports WHERE id = %s",
            (report_id,)
        )
        conn.commit()
    finally:
        conn.close()

    return redirect(url_for("admin_dashboard"))


@app.route("/admin/logout", methods=["POST"])
@admin_required
def admin_logout():
    check_csrf()
    session.clear()
    return redirect(url_for("admin_login"))


@app.route("/health")
def health():
    return jsonify({"status": "healthy"})



# ==============================
# GROWRUSH LIVE SERVER API
# ==============================

import os
import hmac
from flask import request, jsonify
from datetime import datetime, timezone

GROWRUSH_API_KEY = os.getenv("GROWRUSH_API_KEY")


@app.route("/api/server/update", methods=["POST"])
def update_server_status():
    if not GROWRUSH_API_KEY:
        return jsonify({"error": "API key belum dikonfigurasi"}), 500

    supplied_key = request.headers.get("X-GrowRush-Key", "")

    if not hmac.compare_digest(supplied_key, GROWRUSH_API_KEY):
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}

    try:
        online = int(data.get("online_players", 0))

        if online < 0 or online > 100000:
            raise ValueError()

    except (TypeError, ValueError):
        return jsonify({"error": "Jumlah pemain tidak valid"}), 400

    conn = get_db()

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS server_status (
                id INTEGER PRIMARY KEY,
                online_players INTEGER NOT NULL,
                server_status VARCHAR(20) NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL
            )
        """)

        conn.execute("""
            INSERT INTO server_status
            (id, online_players, server_status, updated_at)
            VALUES (1, %s, 'Online', %s)
            ON CONFLICT (id) DO UPDATE SET
                online_players = EXCLUDED.online_players,
                server_status = EXCLUDED.server_status,
                updated_at = EXCLUDED.updated_at
        """, (online, datetime.now(timezone.utc)))

        conn.commit()

        return jsonify({
            "success": True,
            "message": "GrowRush server data updated"
        })

    finally:
        conn.close()


@app.route("/api/server/status")
def get_server_status():
    conn = get_db()

    try:
        result = conn.execute("""
            SELECT online_players, server_status, updated_at
            FROM server_status
            WHERE id = 1
        """).fetchone()

        if not result:
            return jsonify({
                "status": "Waiting for server",
                "online_players": 0,
                "updated_at": None
            })

        updated = result["updated_at"]
        age = (datetime.now(timezone.utc) - updated).total_seconds()

        return jsonify({
            "status": (
                "Online" if age < 60 else "Offline"
            ),
            "online_players": (
                result["online_players"] if age < 60 else 0
            ),
            "updated_at": updated.isoformat()
        })

    finally:
        conn.close()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000)),
        debug=False
    )
