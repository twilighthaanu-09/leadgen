# ensure_column.py
import os
from dotenv import load_dotenv
import mysql.connector

# load .env from project root
load_dotenv()

DB_HOST = os.getenv("DB_HOST")
DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASS")
DB_NAME = os.getenv("DB_NAME")
DB_PORT = int(os.getenv("DB_PORT", "3306"))

TABLE_NAME = "quotes"
COLUMN_NAME = "conversation_id"
COLUMN_DEF = "VARCHAR(255)"

def get_conn():
    return mysql.connector.connect(
        host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME, port=DB_PORT
    )

def column_exists(cursor, table, column):
    cursor.execute(f"SHOW COLUMNS FROM `{table}` LIKE %s", (column,))
    return cursor.fetchone() is not None

def add_column(cursor, table, column, definition):
    cursor.execute(f"ALTER TABLE `{table}` ADD COLUMN `{column}` {definition}")

def main():
    try:
        conn = get_conn()
        cursor = conn.cursor()
        if column_exists(cursor, TABLE_NAME, COLUMN_NAME):
            print(f"Column `{COLUMN_NAME}` already exists in `{TABLE_NAME}` — nothing to do.")
        else:
            print(f"Adding column `{COLUMN_NAME}` to `{TABLE_NAME}`...")
            add_column(cursor, TABLE_NAME, COLUMN_NAME, COLUMN_DEF)
            conn.commit()
            print("✅ Column added successfully.")
    except mysql.connector.Error as err:
        print("❌ MySQL error:", err)
    except Exception as e:
        print("❌ Error:", e)
    finally:
        try:
            cursor.close()
            conn.close()
        except:
            pass

if __name__ == "__main__":
    main()
