# procure_ai/add_column.py
import os
import sys
# Ensure project root is on sys.path (so package imports work)
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import mysql.connector
from procure_ai.db_config import get_connection   # absolute package import

def main():
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("ALTER TABLE quotes ADD COLUMN conversation_id VARCHAR(255)")
        conn.commit()
        print("✅ Column added successfully!")
    except mysql.connector.Error as err:
        print(f"⚠️ {err}")
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    main()
