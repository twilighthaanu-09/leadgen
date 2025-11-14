# procure_ai/utils/store.py
import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "procure_ai.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS conversations (
        conversation_id TEXT PRIMARY KEY,
        customer_email TEXT,
        customer_name TEXT,
        last_message_id TEXT,
        stage TEXT,
        quote_id TEXT,
        history TEXT,
        created_at TEXT,
        updated_at TEXT
    )""")
    c.execute("""
    CREATE TABLE IF NOT EXISTS rfqs (
        rfq_id TEXT PRIMARY KEY,
        conversation_id TEXT,
        vendor_email TEXT,
        message_id TEXT,
        status TEXT,
        offers TEXT,
        created_at TEXT,
        updated_at TEXT
    )""")
    conn.commit()
    conn.close()

def save_conv(conv_id, customer_email, customer_name, message_id, stage, quote_id=None, history=None):
    history_json = json.dumps(history or [])
    now = datetime.utcnow().isoformat()
    conn = get_conn()
    c = conn.cursor()
    c.execute("""
      INSERT OR REPLACE INTO conversations(conversation_id, customer_email, customer_name, last_message_id, stage, quote_id, history, created_at, updated_at)
      VALUES(?,?,?,?,?,?,?,?,?)
    """, (conv_id, customer_email, customer_name, message_id, stage, quote_id, history_json, now, now))
    conn.commit()
    conn.close()

def get_by_message_id(message_id):
    if not message_id:
        return None
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM conversations WHERE last_message_id = ?", (message_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None

def get_by_conv_id(conv_id):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM conversations WHERE conversation_id = ?", (conv_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None

def append_history(conv_id, role, text):
    conv = get_by_conv_id(conv_id)
    if not conv:
        return
    history = json.loads(conv["history"] or "[]")
    history.append({"role": role, "text": text, "ts": datetime.utcnow().isoformat()})
    save_conv(conv_id, conv["customer_email"], conv["customer_name"], conv["last_message_id"], conv["stage"], conv["quote_id"], history)
