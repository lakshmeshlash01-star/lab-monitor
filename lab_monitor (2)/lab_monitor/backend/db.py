import os
import sqlite3
import bcrypt
import psycopg2
from psycopg2.extras import RealDictCursor
from config import Config

DB_FILE = os.path.join(os.path.dirname(__file__), "lab_monitor.db")
USE_SQLITE = False


class SQLiteCursorAdapter:
    def __init__(self, cursor):
        self.cursor = cursor

    def execute(self, sql, params=()):
        sql = sql.replace("%s", "?")
        self.cursor.execute(sql, params)
        return self

    def executemany(self, sql, seq_of_params):
        sql = sql.replace("%s", "?")
        self.cursor.executemany(sql, seq_of_params)
        return self

    def fetchone(self):
        row = self.cursor.fetchone()
        if row is None:
            return None
        return dict(row)

    def fetchall(self):
        rows = self.cursor.fetchall()
        return [dict(r) for r in rows]

    def close(self):
        self.cursor.close()


class SQLiteConnectionAdapter:
    def __init__(self, conn):
        self.conn = conn

    def cursor(self, cursor_factory=None):
        raw_cur = self.conn.cursor()
        return SQLiteCursorAdapter(raw_cur)

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()

    def close(self):
        self.conn.close()


def init_sqlite_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS admins (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")

    cur.execute("""
    CREATE TABLE IF NOT EXISTS systems (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        system_number TEXT UNIQUE NOT NULL,
        hostname TEXT,
        os_name TEXT,
        os_version TEXT,
        cpu TEXT,
        ram TEXT,
        disk TEXT,
        ip_address TEXT,
        mac_address TEXT,
        location TEXT,
        last_reported TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")

    cur.execute("""
    CREATE TABLE IF NOT EXISTS software (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        system_id INTEGER NOT NULL REFERENCES systems(id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        version TEXT,
        publisher TEXT,
        install_date TEXT,
        detected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")

    cur.execute("""
    CREATE TABLE IF NOT EXISTS sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        system_id INTEGER NOT NULL REFERENCES systems(id) ON DELETE CASCADE,
        username TEXT NOT NULL,
        login_time TIMESTAMP NOT NULL,
        logout_time TIMESTAMP NULL
    )""")

    cur.execute("SELECT COUNT(*) FROM admins")
    if cur.fetchone()[0] == 0:
        default_pwd = bcrypt.hashpw(b"admin123", bcrypt.gensalt()).decode()
        cur.execute(
            "INSERT INTO admins (email, password_hash, full_name) VALUES (?, ?, ?)",
            ("admin@lab.com", default_pwd, "Lab Administrator")
        )
        print("[INFO] Default admin created -> Email: admin@lab.com | Password: admin123")

    conn.commit()
    conn.close()


def get_connection():
    global USE_SQLITE
    if not USE_SQLITE:
        try:
            conn = psycopg2.connect(
                host=Config.DB_HOST,
                port=Config.DB_PORT,
                user=Config.DB_USER,
                password=Config.DB_PASSWORD,
                dbname=Config.DB_NAME,
                sslmode="require",
                connect_timeout=3,
            )
            return conn
        except Exception as e:
            print(f"[WARN] PostgreSQL connection failed ({e}). Falling back to local SQLite database ({DB_FILE}).")
            USE_SQLITE = True
            init_sqlite_db()

    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return SQLiteConnectionAdapter(conn)


def get_dict_cursor(conn):
    if isinstance(conn, SQLiteConnectionAdapter):
        return conn.cursor()
    return conn.cursor(cursor_factory=RealDictCursor)

