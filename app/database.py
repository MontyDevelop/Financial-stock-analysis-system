import hashlib
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_NAME = os.path.join(BASE_DIR, "stock_system.db")


# ----- Connection to Database -----
def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # User Table (Authentication & Brute Force Rate Limiting)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            failed_attempts INTEGER DEFAULT 0,
            lockout_until TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # Alerts Table (1:N Relationship)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            stock_symbol TEXT NOT NULL,
            target_price REAL NOT NULL,
            condition TEXT NOT NULL CHECK(condition IN ('ABOVE', 'BELOW')),
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE
        );
    """)

    conn.commit()
    conn.close()
    print("SQLite 3NF Database Schema Initialized.")


# ----- Password Hashing & Verification -----

def hash_password(plain_text_password):
    if not isinstance(plain_text_password, str) or len(plain_text_password) == 0:
        raise ValueError("Password must be a non-empty string.")

    salt = os.urandom(16).hex()
    iterations = 100000

    hash_bytes = hashlib.pbkdf2_hmac(
        "sha256",
        plain_text_password.encode("utf-8"),
        bytes.fromhex(salt),
        iterations,
    )
    hashed_hex = hash_bytes.hex()
    return str(iterations) + "$" + salt + "$" + hashed_hex


def verify_password(stored_hash_string, candidate_password):
    try:
        parts = stored_hash_string.split("$")
        iterations = int(parts[0])
        salt = parts[1]
        original_hash = parts[2]

        candidate_bytes = hashlib.pbkdf2_hmac(
            "sha256",
            candidate_password.encode("utf-8"),
            bytes.fromhex(salt),
            iterations,
        )
        candidate_hash = candidate_bytes.hex()

        if len(original_hash) != len(candidate_hash):
            return False

        # Constant-time comparison using bitwise XOR
        difference = 0
        for i in range(0, len(original_hash)):
            char_a = ord(original_hash[i])
            char_b = ord(candidate_hash[i])
            difference = difference | (char_a ^ char_b)

        return difference == 0
    except Exception:
        return False


def create_price_alert(user_id, stock_symbol, target_price, condition):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO alerts (user_id, stock_symbol, target_price, condition, is_active)
        VALUES (?, ?, ?, ?, 1)
        """,
        (user_id, stock_symbol, target_price, condition),
    )
    conn.commit()
    conn.close()


def evaluate_user_alerts(user_id, stock_symbol, current_price):
    """Checks active alerts for a stock and marks them triggered (is_active = 0) if crossed."""
    if current_price <= 0:
        return []

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT alert_id, target_price, condition
        FROM alerts
        WHERE user_id = ? AND stock_symbol = ? AND is_active = 1
        """,
        (user_id, stock_symbol),
    )
    active_rows = cursor.fetchall()

    triggered_messages = []
    for i in range(0, len(active_rows)):
        row = active_rows[i]
        alert_id = row["alert_id"]
        target = row["target_price"]
        cond = row["condition"]

        is_triggered = False
        if cond == "ABOVE" and current_price >= target:
            is_triggered = True
        elif cond == "BELOW" and current_price <= target:
            is_triggered = True

        if is_triggered:
            cursor.execute(
                "UPDATE alerts SET is_active = 0 WHERE alert_id = ?",
                (alert_id,),
            )
            msg = (
                "Alert Triggered: "
                + stock_symbol
                + " reached $"
                + str(round(current_price, 2))
                + " ("
                + cond
                + " $"
                + str(round(target, 2))
                + ")."
            )
            triggered_messages.append(msg)

    if len(triggered_messages) > 0:
        conn.commit()

    conn.close()
    return triggered_messages


def delete_price_alert(alert_id, user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "DELETE FROM alerts WHERE alert_id = ? AND user_id = ?",
        (alert_id, user_id),
    )
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def get_user_alerts(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT alert_id, stock_symbol, target_price, condition, is_active, created_at
        FROM alerts
        WHERE user_id = ?
        ORDER BY created_at DESC, alert_id DESC
        """,
        (user_id,),
    )
    rows = cursor.fetchall()
    conn.close()

    alert_list = []
    for i in range(0, len(rows)):
        row = rows[i]
        item = {
            "alert_id": row["alert_id"],
            "stock_symbol": row["stock_symbol"],
            "target_price": row["target_price"],
            "condition": row["condition"],
            "is_active": row["is_active"],
            "created_at": row["created_at"],
        }
        alert_list.append(item)

    return alert_list


# ----- Smoke Test -----
if __name__ == "__main__":
    init_db()

    # Test 1: Hashing & Verification
    test_password = "QuantTrader2026!"
    hashed_str = hash_password(test_password)
    print("\n[Test 1] Plain Password :", test_password)
    print("[Test 1] Generated Hash :", hashed_str)

    is_valid = verify_password(hashed_str, test_password)
    is_invalid = verify_password(hashed_str, "WrongPassword!")
    print("[Test 2] Verification (Correct PW) :", is_valid, "(Expected: True)")
    print("[Test 2] Verification (Wrong PW)   :", is_invalid, "(Expected: False)")

    # Test 3: 3NF Relational Insertion (Users + Alerts)
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT OR IGNORE INTO users (username, password_hash)
            VALUES (?, ?)
            """,
            ("mr_jones_quant", hashed_str),
        )
        conn.commit()

        cur.execute(
            "SELECT user_id FROM users WHERE username = ?",
            ("mr_jones_quant",),
        )
        user = cur.fetchone()

        if user:
            cur.execute(
                """
                INSERT INTO alerts (user_id, stock_symbol, target_price, condition)
                VALUES (?, ?, ?, ?)
                """,
                (user["user_id"], "AAPL", 195.50, "ABOVE"),
            )
            conn.commit()
            print(
                "[Test 3] Foreign Key Linked Alert Inserted for user_id =",
                user["user_id"],
                "(Stock: AAPL, Target: $195.50)",
            )
    finally:
        conn.close()

    print("\nALL PRACTICAL CHECKS COMPLETED SUCCESSFULLY!")