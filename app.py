
import os
from datetime import datetime, timezone

import psycopg
from psycopg.rows import dict_row
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

DATABASE_URL = os.getenv("DATABASE_URL")


def get_db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL belum dikonfigurasi")

    return psycopg.connect(
        DATABASE_URL,
        sslmode="require",
        row_factory=dict_row
    )


def init_db():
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
    finally:
        conn.close()


@app.before_request
def prepare_database():
    init_db()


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


@app.route("/health")
def health():
    return jsonify({"status": "healthy"})


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000)),
        debug=False
    )
