# procure_ai/db_schema.py

from .db_config import get_db_connection

def init_schema():
    """Creates all necessary tables in the RDS database (safe to rerun)."""
    conn = get_db_connection()
    cur = conn.cursor()

    # Table 1: Conversations
    cur.execute("""
    CREATE TABLE IF NOT EXISTS conversations (
        conversation_id VARCHAR(128) PRIMARY KEY,
        stage VARCHAR(128),
        history JSON,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Table 2: Quotes
    cur.execute("""
    CREATE TABLE IF NOT EXISTS quotes (
        quote_id VARCHAR(128) PRIMARY KEY,
        conversation_id VARCHAR(128),
        payload TEXT,
        sent BOOLEAN DEFAULT FALSE,
        provider_message_id VARCHAR(255),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    cur.close()
    conn.close()
    print("✅ Database schema initialized successfully.")

if __name__ == "__main__":
    init_schema()
    