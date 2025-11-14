import os
import mysql.connector
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

try:
    connection = mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASS"),
        database=os.getenv("DB_NAME"),
        port=os.getenv("DB_PORT")
    )

    if connection.is_connected():
        print("✅ Database connection successful!")
        cursor = connection.cursor()
        cursor.execute("SELECT DATABASE();")
        record = cursor.fetchone()
        print("📚 Connected to database:", record[0])
        
        # Optional: Check what tables exist
        cursor.execute("SHOW TABLES;")
        tables = cursor.fetchall()
        print("🧾 Tables:", [t[0] for t in tables])

except mysql.connector.Error as err:
    print("❌ Database connection failed.")
    print("Error:", err)

finally:
    if 'connection' in locals() and connection.is_connected():
        connection.close()
        print("🔌 Connection closed.")
