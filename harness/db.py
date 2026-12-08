"""SQLite database for inbox, outbox, timers, approvals, and memory."""
import sqlite3
import json
import os
from datetime import datetime
from pathlib import Path

DB_PATH = os.environ.get("AGENT_DB", "agent.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS inbox (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel TEXT NOT NULL,
            sender TEXT NOT NULL,
            content TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT (datetime('now')),
            processed_at TEXT
        );

        CREATE TABLE IF NOT EXISTS outbox (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel TEXT NOT NULL,
            recipient TEXT NOT NULL,
            content TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT (datetime('now')),
            delivered_at TEXT
        );

        CREATE TABLE IF NOT EXISTS timers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            cron_expr TEXT,
            next_run TEXT NOT NULL,
            action TEXT NOT NULL,
            payload TEXT DEFAULT '{}',
            enabled INTEGER DEFAULT 1,
            last_run TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS approvals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action_type TEXT NOT NULL,
            description TEXT NOT NULL,
            payload TEXT DEFAULT '{}',
            status TEXT DEFAULT 'pending',
            decided_by TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            decided_at TEXT
        );

        CREATE TABLE IF NOT EXISTS memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT NOT NULL UNIQUE,
            value TEXT NOT NULL,
            category TEXT DEFAULT 'general',
            updated_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            channel TEXT DEFAULT 'web',
            created_at TEXT DEFAULT (datetime('now'))
        );
    """)
    conn.commit()
    conn.close()


class Inbox:
    @staticmethod
    def push(channel, sender, content):
        conn = get_conn()
        conn.execute(
            "INSERT INTO inbox (channel, sender, content) VALUES (?, ?, ?)",
            (channel, sender, content),
        )
        conn.commit()
        msg_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.close()
        return msg_id

    @staticmethod
    def get_pending():
        conn = get_conn()
        rows = conn.execute(
            "SELECT * FROM inbox WHERE status='pending' ORDER BY created_at"
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def mark_processed(msg_id):
        conn = get_conn()
        conn.execute(
            "UPDATE inbox SET status='processed', processed_at=datetime('now') WHERE id=?",
            (msg_id,),
        )
        conn.commit()
        conn.close()

    @staticmethod
    def all(limit=50):
        conn = get_conn()
        rows = conn.execute(
            "SELECT * FROM inbox ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]


class Outbox:
    @staticmethod
    def push(channel, recipient, content):
        conn = get_conn()
        conn.execute(
            "INSERT INTO outbox (channel, recipient, content) VALUES (?, ?, ?)",
            (channel, recipient, content),
        )
        conn.commit()
        msg_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.close()
        return msg_id

    @staticmethod
    def get_pending():
        conn = get_conn()
        rows = conn.execute(
            "SELECT * FROM outbox WHERE status='pending' ORDER BY created_at"
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def mark_delivered(msg_id):
        conn = get_conn()
        conn.execute(
            "UPDATE outbox SET status='delivered', delivered_at=datetime('now') WHERE id=?",
            (msg_id,),
        )
        conn.commit()
        conn.close()

    @staticmethod
    def all(limit=50):
        conn = get_conn()
        rows = conn.execute(
            "SELECT * FROM outbox ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]


class Timers:
    @staticmethod
    def create(name, cron_expr, action, payload=None, next_run=None):
        if next_run is None:
            next_run = datetime.utcnow().isoformat()
        conn = get_conn()
        conn.execute(
            "INSERT OR REPLACE INTO timers (name, cron_expr, next_run, action, payload) VALUES (?, ?, ?, ?, ?)",
            (name, cron_expr, next_run, action, json.dumps(payload or {})),
        )
        conn.commit()
        conn.close()

    @staticmethod
    def get_due():
        now = datetime.utcnow().isoformat()
        conn = get_conn()
        rows = conn.execute(
            "SELECT * FROM timers WHERE enabled=1 AND next_run <= ? ORDER BY next_run",
            (now,),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def update_next_run(timer_id, next_run):
        conn = get_conn()
        conn.execute(
            "UPDATE timers SET next_run=?, last_run=datetime('now') WHERE id=?",
            (next_run, timer_id),
        )
        conn.commit()
        conn.close()

    @staticmethod
    def all():
        conn = get_conn()
        rows = conn.execute("SELECT * FROM timers ORDER BY created_at DESC").fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def toggle(timer_id, enabled):
        conn = get_conn()
        conn.execute("UPDATE timers SET enabled=? WHERE id=?", (enabled, timer_id))
        conn.commit()
        conn.close()

    @staticmethod
    def delete(timer_id):
        conn = get_conn()
        conn.execute("DELETE FROM timers WHERE id=?", (timer_id,))
        conn.commit()
        conn.close()


class Approvals:
    @staticmethod
    def request(action_type, description, payload=None):
        conn = get_conn()
        conn.execute(
            "INSERT INTO approvals (action_type, description, payload) VALUES (?, ?, ?)",
            (action_type, description, json.dumps(payload or {})),
        )
        conn.commit()
        approval_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.close()
        return approval_id

    @staticmethod
    def decide(approval_id, status, decided_by="user"):
        conn = get_conn()
        conn.execute(
            "UPDATE approvals SET status=?, decided_by=?, decided_at=datetime('now') WHERE id=?",
            (status, decided_by, approval_id),
        )
        conn.commit()
        conn.close()

    @staticmethod
    def get_pending():
        conn = get_conn()
        rows = conn.execute(
            "SELECT * FROM approvals WHERE status='pending' ORDER BY created_at DESC"
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def all(limit=50):
        conn = get_conn()
        rows = conn.execute(
            "SELECT * FROM approvals ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]


class Memory:
    @staticmethod
    def set(key, value, category="general"):
        conn = get_conn()
        conn.execute(
            "INSERT OR REPLACE INTO memory (key, value, category, updated_at) VALUES (?, ?, ?, datetime('now'))",
            (key, value, category),
        )
        conn.commit()
        conn.close()

    @staticmethod
    def get(key):
        conn = get_conn()
        row = conn.execute("SELECT * FROM memory WHERE key=?", (key,)).fetchone()
        conn.close()
        return dict(row) if row else None

    @staticmethod
    def search(query):
        conn = get_conn()
        rows = conn.execute(
            "SELECT * FROM memory WHERE key LIKE ? OR value LIKE ? ORDER BY updated_at DESC",
            (f"%{query}%", f"%{query}%"),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def all():
        conn = get_conn()
        rows = conn.execute(
            "SELECT * FROM memory ORDER BY updated_at DESC"
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def delete(key):
        conn = get_conn()
        conn.execute("DELETE FROM memory WHERE key=?", (key,))
        conn.commit()
        conn.close()


class Conversations:
    @staticmethod
    def add(role, content, channel="web"):
        conn = get_conn()
        conn.execute(
            "INSERT INTO conversations (role, content, channel) VALUES (?, ?, ?)",
            (role, content, channel),
        )
        conn.commit()
        conn.close()

    @staticmethod
    def recent(limit=50, channel=None):
        conn = get_conn()
        if channel:
            rows = conn.execute(
                "SELECT * FROM conversations WHERE channel=? ORDER BY created_at DESC LIMIT ?",
                (channel, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM conversations ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        conn.close()
        return list(reversed([dict(r) for r in rows]))
