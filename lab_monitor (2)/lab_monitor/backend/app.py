"""
Lab Network Monitoring System - Backend API
Database: Supabase (PostgreSQL)
Run with: python app.py
"""
import json
from functools import wraps
from datetime import datetime, timedelta, timezone, date

import jwt
import bcrypt
from flask import Flask, request, jsonify
from flask.json.provider import DefaultJSONProvider
from flask_cors import CORS

from config import Config
from db import get_connection, get_dict_cursor


class _DatetimeJSONProvider(DefaultJSONProvider):
    """Extend Flask's JSON encoder to handle datetime/date objects returned
    by psycopg2 (RealDictCursor) which are not JSON-serialisable by default."""

    def default(self, obj):
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        return super().default(obj)


app = Flask(__name__)
app.json_provider_class = _DatetimeJSONProvider
app.json = _DatetimeJSONProvider(app)
CORS(app)  # In production, restrict origins to your frontend's domain


# ----------------------------------------------------------------------
# Auth helpers
# ----------------------------------------------------------------------
def generate_token(admin_id, email):
    payload = {
        "admin_id": admin_id,
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(hours=Config.JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, Config.JWT_SECRET, algorithm="HS256")


def admin_required(f):
    """Decorator: requires a valid 'Authorization: Bearer <token>' header."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "Missing or invalid Authorization header"}), 401
        token = auth_header.split(" ", 1)[1]
        try:
            payload = jwt.decode(token, Config.JWT_SECRET, algorithms=["HS256"])
            request.admin_id = payload.get("admin_id")
            request.admin_email = payload.get("email")
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Session expired, please log in again"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid token"}), 401
        return f(*args, **kwargs)
    return wrapper


def agent_key_required(f):
    """Decorator: requires the shared agent API key (for lab-machine agents, not admins)."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        key = request.headers.get("X-Agent-Key", "")
        if key != Config.AGENT_API_KEY:
            return jsonify({"error": "Invalid agent key"}), 401
        return f(*args, **kwargs)
    return wrapper


# ----------------------------------------------------------------------
# Admin auth routes
# ----------------------------------------------------------------------
@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    conn = get_connection()
    try:
        cur = get_dict_cursor(conn)
        cur.execute("SELECT id, email, password_hash, full_name FROM admins WHERE email = %s", (email,))
        admin = cur.fetchone()
        cur.close()
    finally:
        conn.close()

    if not admin or not bcrypt.checkpw(password.encode(), admin["password_hash"].encode()):
        return jsonify({"error": "Invalid email or password"}), 401

    token = generate_token(admin["id"], admin["email"])
    return jsonify({
        "token": token,
        "admin": {"email": admin["email"], "full_name": admin["full_name"]}
    })


@app.route("/api/auth/update-credentials", methods=["POST"])
@admin_required
def update_credentials():
    data = request.get_json(force=True)
    new_email = (data.get("email") or "").strip().lower()
    new_password = data.get("new_password") or ""
    current_password = data.get("current_password") or ""
    full_name = data.get("full_name") or ""

    if not current_password:
        return jsonify({"error": "Current password is required to make changes"}), 400

    conn = get_connection()
    try:
        cur = get_dict_cursor(conn)
        cur.execute("SELECT id, email, password_hash, full_name FROM admins WHERE id = %s", (request.admin_id,))
        admin = cur.fetchone()

        if not admin or not bcrypt.checkpw(current_password.encode(), admin["password_hash"].encode()):
            cur.close()
            return jsonify({"error": "Current password is incorrect"}), 401

        updated_email = new_email if new_email else admin["email"]
        updated_name = full_name if full_name else admin["full_name"]

        if new_password:
            new_hash = bcrypt.hashpw(new_password.encode(), bcrypt.gensalt()).decode()
            cur.execute("UPDATE admins SET email=%s, password_hash=%s, full_name=%s WHERE id=%s",
                        (updated_email, new_hash, updated_name, request.admin_id))
        else:
            cur.execute("UPDATE admins SET email=%s, full_name=%s WHERE id=%s",
                        (updated_email, updated_name, request.admin_id))

        conn.commit()
        cur.close()
    finally:
        conn.close()

    new_token = generate_token(request.admin_id, updated_email)
    return jsonify({
        "message": "Credentials updated successfully",
        "token": new_token,
        "admin": {"email": updated_email, "full_name": updated_name}
    })



# ----------------------------------------------------------------------
# System listing & lookup
# ----------------------------------------------------------------------
@app.route("/api/systems", methods=["GET"])
@admin_required
def list_systems():
    conn = get_connection()
    try:
        cur = get_dict_cursor(conn)
        cur.execute("SELECT system_number, hostname, ip_address, location, last_reported FROM systems ORDER BY system_number")
        systems = cur.fetchall()
        cur.close()
    finally:
        conn.close()
    return jsonify(systems)


def _find_system(cur, identifier):
    """Look up a system by its system_number OR its current ip_address."""
    cur.execute(
        "SELECT * FROM systems WHERE system_number = %s OR ip_address = %s",
        (identifier, identifier)
    )
    return cur.fetchone()


def _get_system_id(cur, identifier):
    row = _find_system(cur, identifier)
    return row["id"] if row else None


@app.route("/api/systems/lookup/<identifier>", methods=["GET"])
@admin_required
def lookup_system(identifier):
    """Resolve a system_number OR ip_address to the canonical system_number.
    Used by the frontend so the admin can type either one into the search box."""
    conn = get_connection()
    try:
        cur = get_dict_cursor(conn)
        row = _find_system(cur, identifier)
        cur.close()
    finally:
        conn.close()

    if not row:
        return jsonify({"error": "No system found matching that system number or IP address"}), 404
    return jsonify({"system_number": row["system_number"]})


@app.route("/api/systems/<identifier>/os", methods=["GET"])
@admin_required
def get_os_details(identifier):
    conn = get_connection()
    try:
        cur = get_dict_cursor(conn)
        row = _find_system(cur, identifier)
        cur.close()
    finally:
        conn.close()

    if not row:
        return jsonify({"error": "System not found"}), 404
    row.pop("id", None)
    return jsonify(row)


@app.route("/api/systems/<identifier>/software", methods=["GET"])
@admin_required
def get_software(identifier):
    conn = get_connection()
    try:
        cur = get_dict_cursor(conn)
        system_id = _get_system_id(cur, identifier)
        if not system_id:
            return jsonify({"error": "System not found"}), 404
        cur.execute("""SELECT name, version, publisher, install_date, detected_at
                       FROM software WHERE system_id = %s ORDER BY name""", (system_id,))
        rows = cur.fetchall()
        cur.close()
    finally:
        conn.close()
    return jsonify(rows)


@app.route("/api/systems/<identifier>/sessions", methods=["GET"])
@admin_required
def get_sessions(identifier):
    conn = get_connection()
    try:
        cur = get_dict_cursor(conn)
        system_id = _get_system_id(cur, identifier)
        if not system_id:
            return jsonify({"error": "System not found"}), 404
        cur.execute("""SELECT username, login_time, logout_time
                       FROM sessions WHERE system_id = %s
                       ORDER BY login_time DESC""", (system_id,))
        rows = cur.fetchall()
        cur.close()
    finally:
        conn.close()
    return jsonify(rows)


@app.route("/api/systems/<identifier>/all", methods=["GET"])
@admin_required
def get_all_details(identifier):
    conn = get_connection()
    try:
        cur = get_dict_cursor(conn)
        system = _find_system(cur, identifier)
        if not system:
            return jsonify({"error": "System not found"}), 404

        cur.execute("""SELECT name, version, publisher, install_date, detected_at
                       FROM software WHERE system_id = %s ORDER BY name""", (system["id"],))
        software = cur.fetchall()

        cur.execute("""SELECT username, login_time, logout_time
                       FROM sessions WHERE system_id = %s
                       ORDER BY login_time DESC""", (system["id"],))
        sessions = cur.fetchall()
        cur.close()
    finally:
        conn.close()

    return jsonify({"system": system, "software": software, "sessions": sessions})


# ----------------------------------------------------------------------
# Agent reporting endpoint (called by the script running on each lab PC)
# ----------------------------------------------------------------------
@app.route("/api/report", methods=["POST"])
@agent_key_required
def report():
    data = request.get_json(force=True)
    system_number = data.get("system_number")
    if not system_number:
        return jsonify({"error": "system_number is required"}), 400

    conn = get_connection()
    try:
        cur = get_dict_cursor(conn)

        # Upsert system record
        cur.execute("SELECT id FROM systems WHERE system_number = %s", (system_number,))
        row = cur.fetchone()

        fields = {
            "hostname": data.get("hostname"),
            "os_name": data.get("os_name"),
            "os_version": data.get("os_version"),
            "cpu": data.get("cpu"),
            "ram": data.get("ram"),
            "disk": data.get("disk"),
            "ip_address": data.get("ip_address"),
            "mac_address": data.get("mac_address"),
            "location": data.get("location"),
        }

        if row:
            system_id = row["id"]
            cur.execute("""UPDATE systems SET hostname=%s, os_name=%s, os_version=%s, cpu=%s,
                           ram=%s, disk=%s, ip_address=%s, mac_address=%s, location=%s
                           WHERE id=%s""",
                        (*fields.values(), system_id))
        else:
            # Postgres has no lastrowid - use RETURNING id instead
            cur.execute("""INSERT INTO systems (system_number, hostname, os_name, os_version,
                           cpu, ram, disk, ip_address, mac_address, location)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                           RETURNING id""",
                        (system_number, *fields.values()))
            system_id = cur.fetchone()["id"]

        # Replace the software snapshot for this system
        software_list = data.get("software", [])
        if software_list:
            cur.execute("DELETE FROM software WHERE system_id = %s", (system_id,))
            cur.executemany(
                """INSERT INTO software (system_id, name, version, publisher, install_date)
                   VALUES (%s, %s, %s, %s, %s)""",
                [(system_id, s.get("name"), s.get("version"), s.get("publisher"), s.get("install_date"))
                 for s in software_list]
            )

        # Record current logged-in user session (if provided)
        current_user = data.get("current_user")
        login_time = data.get("login_time")
        if current_user and login_time:
            # Avoid duplicate open sessions for the same user/login_time
            cur.execute("""SELECT id FROM sessions WHERE system_id=%s AND username=%s
                           AND login_time=%s""", (system_id, current_user, login_time))
            if not cur.fetchone():
                cur.execute("""INSERT INTO sessions (system_id, username, login_time)
                               VALUES (%s, %s, %s)""", (system_id, current_user, login_time))

        conn.commit()
        cur.close()
    finally:
        conn.close()

    return jsonify({"status": "ok", "system_number": system_number})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
