import os
import sqlite3


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
DB_PATH = os.path.join(INSTANCE_DIR, "fraudshield.db")


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def column_exists(cursor, table_name, column_name):
    cursor.execute(f"PRAGMA table_info({table_name})")
    return any(row[1] == column_name for row in cursor.fetchall())


def ensure_column(cursor, table_name, column_name, definition):
    if not column_exists(cursor, table_name, column_name):
        cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")


def init_db():
    os.makedirs(INSTANCE_DIR, exist_ok=True)
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'fraud_analyst',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    ensure_column(cursor, "users", "role", "TEXT DEFAULT 'fraud_analyst'")
    cursor.execute("UPDATE users SET role = 'fraud_analyst'")

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            transaction_id TEXT,
            amount REAL NOT NULL,
            transaction_type TEXT,
            oldbalanceOrg REAL,
            newbalanceOrg REAL,
            oldbalanceDest REAL,
            newbalanceDest REAL,
            probability REAL,
            risk_score INTEGER,
            risk_level TEXT,
            decision TEXT,
            prediction INTEGER,
            timestamp TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """
    )

    ensure_column(cursor, "transactions", "transaction_id", "TEXT")
    ensure_column(cursor, "transactions", "transaction_type", "TEXT")
    ensure_column(cursor, "transactions", "oldbalanceOrg", "REAL")
    ensure_column(cursor, "transactions", "newbalanceOrg", "REAL")
    ensure_column(cursor, "transactions", "oldbalanceDest", "REAL")
    ensure_column(cursor, "transactions", "newbalanceDest", "REAL")
    ensure_column(cursor, "transactions", "probability", "REAL")
    ensure_column(cursor, "transactions", "risk_score", "INTEGER")
    ensure_column(cursor, "transactions", "risk_level", "TEXT")
    ensure_column(cursor, "transactions", "decision", "TEXT")
    ensure_column(cursor, "transactions", "prediction", "INTEGER")
    ensure_column(cursor, "transactions", "timestamp", "TEXT")

    if column_exists(cursor, "transactions", "type"):
        cursor.execute(
            """
            UPDATE transactions
            SET transaction_type = COALESCE(transaction_type, type)
            """
        )
    if column_exists(cursor, "transactions", "fraud_probability"):
        cursor.execute(
            """
            UPDATE transactions
            SET probability = COALESCE(probability, fraud_probability)
            """
        )
    if column_exists(cursor, "transactions", "isFraud_pred"):
        cursor.execute(
            """
            UPDATE transactions
            SET prediction = COALESCE(prediction, isFraud_pred)
            """
        )
    cursor.execute(
        """
        UPDATE transactions
        SET transaction_id = COALESCE(transaction_id, 'LEGACY-' || id)
        """
    )
    cursor.execute(
        """
        UPDATE transactions
        SET timestamp = COALESCE(timestamp, CURRENT_TIMESTAMP)
        """
    )
    cursor.execute(
        """
        DELETE FROM transactions
        WHERE transaction_type IS NULL
           OR transaction_type NOT IN (
                'P2P_TRANSFER',
                'MERCHANT_PAYMENT',
                'BILL_PAYMENT',
                'REQUEST_PAYMENT',
                'AUTOPAY'
           )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS user_profile (
            user_id INTEGER PRIMARY KEY,
            display_name TEXT,
            email TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """
    )

    cursor.execute("CREATE INDEX IF NOT EXISTS idx_transactions_user_id ON transactions(user_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_transactions_timestamp ON transactions(timestamp)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_transactions_risk_score ON transactions(risk_score)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_activity_user_id ON activity_log(user_id)")

    conn.commit()
    conn.close()


def has_users():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    count = cursor.fetchone()[0]
    conn.close()
    return count > 0


def create_user(username, password_hash, role="fraud_analyst"):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
        (username, password_hash, "fraud_analyst"),
    )
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()
    return user_id


def get_user_by_username(username):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, username, password, role FROM users WHERE username = ?",
        (username,),
    )
    row = cursor.fetchone()
    conn.close()
    return row


def get_user_by_id(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, username, password, role FROM users WHERE id = ?",
        (user_id,),
    )
    row = cursor.fetchone()
    conn.close()
    return row


def get_user_profile(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT display_name, email FROM user_profile WHERE user_id = ?",
        (user_id,),
    )
    row = cursor.fetchone()
    conn.close()
    if row is None:
        return None
    return {"display_name": row["display_name"], "email": row["email"]}


def update_user_profile(user_id, display_name, email):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO user_profile (user_id, display_name, email)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            display_name = excluded.display_name,
            email = excluded.email
        """,
        (user_id, display_name or None, email or None),
    )
    conn.commit()
    conn.close()


def update_user_password(user_id, password_hash):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET password = ? WHERE id = ?", (password_hash, user_id))
    conn.commit()
    conn.close()


def add_activity_log(user_id, action, details=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO activity_log (user_id, action, details) VALUES (?, ?, ?)",
        (user_id, action, details),
    )
    conn.commit()
    conn.close()


def get_activity_log(user_id, limit=20):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT action, details, created_at
        FROM activity_log
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (user_id, limit),
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def save_transaction(transaction):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO transactions (
            user_id,
            transaction_id,
            amount,
            transaction_type,
            oldbalanceOrg,
            newbalanceOrg,
            oldbalanceDest,
            newbalanceDest,
            probability,
            risk_score,
            risk_level,
            decision,
            prediction,
            timestamp
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            transaction["user_id"],
            transaction["transaction_id"],
            transaction["amount"],
            transaction["transaction_type"],
            transaction["oldbalanceOrg"],
            transaction["newbalanceOrg"],
            transaction["oldbalanceDest"],
            transaction["newbalanceDest"],
            transaction["probability"],
            transaction["risk_score"],
            transaction["risk_level"],
            transaction["decision"],
            transaction["prediction"],
            transaction["timestamp"],
        ),
    )
    conn.commit()
    conn.close()


def get_dashboard_stats(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT
            COUNT(*) AS total_transactions,
            COALESCE(SUM(CASE WHEN prediction = 1 THEN 1 ELSE 0 END), 0) AS fraud_transactions,
            COALESCE(SUM(amount), 0) AS total_amount,
            COALESCE(SUM(CASE WHEN prediction = 1 THEN amount ELSE 0 END), 0) AS fraud_amount,
            COALESCE(SUM(CASE WHEN risk_score >= 40 THEN 1 ELSE 0 END), 0) AS active_alerts
        FROM transactions
        WHERE user_id = ?
        """,
        (user_id,),
    )
    row = cursor.fetchone()
    conn.close()

    total_transactions = row["total_transactions"]
    fraud_transactions = row["fraud_transactions"]
    return {
        "total_transactions": total_transactions,
        "fraud_transactions": fraud_transactions,
        "total_amount": row["total_amount"],
        "fraud_amount": row["fraud_amount"],
        "active_alerts": row["active_alerts"],
        "fraud_percentage": (fraud_transactions / total_transactions * 100) if total_transactions else 0,
    }


def fetch_transactions(query, params):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_recent_transactions(user_id, limit=20):
    return fetch_transactions(
        """
        SELECT
            id,
            transaction_id,
            amount,
            transaction_type,
            probability,
            risk_score,
            risk_level,
            decision,
            prediction,
            timestamp
        FROM transactions
        WHERE user_id = ?
        ORDER BY timestamp DESC, id DESC
        LIMIT ?
        """,
        (user_id, limit),
    )


def get_alert_transactions(user_id, limit=20):
    return fetch_transactions(
        """
        SELECT
            id,
            transaction_id,
            amount,
            transaction_type,
            probability,
            risk_score,
            risk_level,
            decision,
            prediction,
            timestamp
        FROM transactions
        WHERE user_id = ? AND risk_score >= 40
        ORDER BY timestamp DESC, id DESC
        LIMIT ?
        """,
        (user_id, limit),
    )
