"""
Lightweight SQLite persistence layer — plain sqlite3, no ORM.
"""
import sqlite3
import uuid
import json
import datetime
from contextlib import contextmanager

from config import DATABASE_PATH


def _connect():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def get_db():
    conn = _connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _add_column_if_missing(conn, table: str, column: str, coltype: str):
    existing = [row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {coltype}")


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                num_pages INTEGER DEFAULT 0,
                num_chunks INTEGER DEFAULT 0,
                uploaded_at TEXT NOT NULL,
                is_saved INTEGER DEFAULT 1,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                document_id TEXT,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_messages (
                id TEXT PRIMARY KEY,
                chat_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                citations_json TEXT,
                follow_ups_json TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS api_keys (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                key_value TEXT NOT NULL,
                is_active INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
        """)
        # Migration: repairs database files created before this column existed.
        _add_column_if_missing(conn, "documents", "is_saved", "INTEGER DEFAULT 1")


# ---------- Users ----------

def create_user(name: str, email: str, password_hash: str) -> dict:
    user_id = str(uuid.uuid4())
    created_at = datetime.datetime.utcnow().isoformat()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO users (id, name, email, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, name, email.lower().strip(), password_hash, created_at),
        )
    return {"id": user_id, "name": name, "email": email}


def get_user_by_email(email: str):
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email.lower().strip(),)
        ).fetchone()
        return dict(row) if row else None


# ---------- API keys (generic — not limited to any one provider) ----------

def add_api_key(user_id: str, name: str, key_value: str) -> dict:
    key_id = str(uuid.uuid4())
    created_at = datetime.datetime.utcnow().isoformat()
    make_active = len(list_api_keys(user_id)) == 0  # first key added becomes active automatically
    with get_db() as conn:
        if make_active:
            conn.execute("UPDATE api_keys SET is_active = 0 WHERE user_id = ?", (user_id,))
        conn.execute(
            "INSERT INTO api_keys (id, user_id, name, key_value, is_active, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (key_id, user_id, name, key_value, 1 if make_active else 0, created_at),
        )
    return {"id": key_id, "name": name, "key_value": key_value, "is_active": make_active}


def list_api_keys(user_id: str):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM api_keys WHERE user_id = ? ORDER BY created_at ASC", (user_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_active_api_key(user_id: str):
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM api_keys WHERE user_id = ? AND is_active = 1", (user_id,)
        ).fetchone()
        return dict(row) if row else None


def set_active_api_key(user_id: str, key_id: str):
    with get_db() as conn:
        conn.execute("UPDATE api_keys SET is_active = 0 WHERE user_id = ?", (user_id,))
        conn.execute("UPDATE api_keys SET is_active = 1 WHERE id = ? AND user_id = ?", (key_id, user_id))


def delete_api_key(key_id: str, user_id: str):
    with get_db() as conn:
        conn.execute("DELETE FROM api_keys WHERE id = ? AND user_id = ?", (key_id, user_id))


# ---------- Documents ----------

def create_document(user_id: str, filename: str, num_pages: int, num_chunks: int, is_saved: bool = True) -> dict:
    doc_id = str(uuid.uuid4())
    uploaded_at = datetime.datetime.utcnow().isoformat()
    with get_db() as conn:
        conn.execute(
            """INSERT INTO documents (id, user_id, filename, num_pages, num_chunks, uploaded_at, is_saved)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (doc_id, user_id, filename, num_pages, num_chunks, uploaded_at, 1 if is_saved else 0),
        )
    return {
        "id": doc_id, "filename": filename, "num_pages": num_pages,
        "num_chunks": num_chunks, "uploaded_at": uploaded_at, "is_saved": is_saved,
    }


def list_documents(user_id: str):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM documents WHERE user_id = ? ORDER BY uploaded_at DESC",
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def list_unsaved_documents(user_id: str):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM documents WHERE user_id = ? AND is_saved = 0", (user_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_document(doc_id: str, user_id: str):
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM documents WHERE id = ? AND user_id = ?", (doc_id, user_id)
        ).fetchone()
        return dict(row) if row else None


def delete_document(doc_id: str, user_id: str):
    with get_db() as conn:
        conn.execute(
            "DELETE FROM documents WHERE id = ? AND user_id = ?", (doc_id, user_id)
        )


# ---------- Chats ----------

def create_chat(user_id: str, document_id: str, title: str) -> dict:
    chat_id = str(uuid.uuid4())
    created_at = datetime.datetime.utcnow().isoformat()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO chats (id, user_id, document_id, title, created_at) VALUES (?, ?, ?, ?, ?)",
            (chat_id, user_id, document_id, title, created_at),
        )
    return {"id": chat_id, "user_id": user_id, "document_id": document_id, "title": title, "created_at": created_at}


def list_chats(user_id: str):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM chats WHERE user_id = ? ORDER BY created_at DESC", (user_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_chat(chat_id: str, user_id: str):
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM chats WHERE id = ? AND user_id = ?", (chat_id, user_id)
        ).fetchone()
        return dict(row) if row else None


def delete_chat(chat_id: str, user_id: str):
    with get_db() as conn:
        conn.execute("DELETE FROM chats WHERE id = ? AND user_id = ?", (chat_id, user_id))


def add_chat_message(chat_id: str, role: str, content: str, citations=None, follow_ups=None):
    msg_id = str(uuid.uuid4())
    created_at = datetime.datetime.utcnow().isoformat()
    with get_db() as conn:
        conn.execute(
            """INSERT INTO chat_messages (id, chat_id, role, content, citations_json, follow_ups_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (msg_id, chat_id, role, content, json.dumps(citations or []), json.dumps(follow_ups or []), created_at),
        )


def list_chat_messages(chat_id: str):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM chat_messages WHERE chat_id = ? ORDER BY created_at ASC", (chat_id,)
        ).fetchall()
        messages = []
        for r in rows:
            d = dict(r)
            messages.append({
                "role": d["role"],
                "content": d["content"],
                "citations": json.loads(d["citations_json"] or "[]"),
                "follow_ups": json.loads(d["follow_ups_json"] or "[]"),
            })
        return messages