
from flask import Flask, render_template, request, jsonify
import sqlite3
import os
from datetime import datetime

app = Flask(__name__)

DATABASE = "growrush.db"

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            category TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS players (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/stats")
def stats():
    conn = get_db()

    players = conn.execute(
        "SELECT COUNT(*) FROM players"
    ).fetchone()[0]

    reports = conn.execute(
        "SELECT COUNT(*) FROM reports"
    ).fetchone()[0]

    conn.close()

    return jsonify({
        "players": players,
        "reports": reports,
        "status": "Online"
    })

@app.route("/api/players", methods=["GET"])
def get_players():
    conn = get_db()

    players = conn.execute(
        "SELECT username, created_at FROM players ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return jsonify([dict(player) for player in players])

@app.route("/api/players", methods=["POST"])
def add_player():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "").strip()

    if not username:
        return jsonify({"error": "Username wajib diisi"}), 400

    conn = get_db()

    try:
        conn.execute(
            "INSERT INTO players (username, created_at) VALUES (?, ?)",
            (username, datetime.now().isoformat())
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "Username sudah terdaftar"}), 409

    conn.close()

    return jsonify({"success": True})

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

    conn.execute(
        """INSERT INTO reports
        (username, category, message, created_at)
        VALUES (?, ?, ?, ?)""",
        (username, category, message, datetime.now().isoformat())
    )

    conn.commit()
    conn.close()

    return jsonify({"success": True})

@app.route("/health")
def health():
    return jsonify({"status": "healthy"})

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=False)
