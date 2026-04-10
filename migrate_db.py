"""
One-shot migration script.
Run: python migrate_db.py
"""
import sqlite3
import os
from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(os.path.dirname(__file__), 'pdbms.db')

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

# 1. Add is_active to user table
try:
    c.execute("ALTER TABLE user ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1")
    print("[+] user.is_active added")
except sqlite3.OperationalError as e:
    print(f"[~] user.is_active: {e}")

# 2. Add created_at to patients table
try:
    c.execute("ALTER TABLE patients ADD COLUMN created_at DATETIME")
    # backfill with a placeholder
    c.execute("UPDATE patients SET created_at = '2024-01-01 00:00:00' WHERE created_at IS NULL")
    print("[+] patients.created_at added")
except sqlite3.OperationalError as e:
    print(f"[~] patients.created_at: {e}")

conn.commit()

# 3. Create admin user if not exists
existing = c.execute("SELECT id FROM user WHERE email='admin@hospital.com'").fetchone()
if existing:
    print("[~] Admin user already exists")
else:
    hashed = generate_password_hash("Admin@123")
    c.execute(
        "INSERT INTO user (username, usertype, email, password, is_active) VALUES (?,?,?,?,?)",
        ("Admin", "Admin", "admin@hospital.com", hashed, 1)
    )
    conn.commit()
    print("[+] Admin user created: admin@hospital.com / Admin@123")

conn.close()
print("\nMigration complete.")
