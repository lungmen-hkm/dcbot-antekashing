from .connection import get_connection

def get_user(user_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    return row

def create_user(user_id, balance=100, last_daily=0):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO users (user_id, balance, last_daily) VALUES (%s, %s, %s)", (user_id, balance, last_daily))
    conn.commit()
    cursor.close()
    conn.close()

def update_balance(user_id, new_balance):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET balance = %s WHERE user_id = %s", (new_balance, user_id))
    conn.commit()
    cursor.close()
    conn.close()

def update_daily(user_id, new_balance, last_daily):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET balance = %s, last_daily = %s WHERE user_id = %s", (new_balance, last_daily, user_id))
    conn.commit()
    cursor.close()
    conn.close()

def get_top_users(limit=5):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT user_id, balance FROM users ORDER BY balance DESC LIMIT %s", (limit,))
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows

def update_loan(user_id, loan_amount, loan_time):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET loan_amount = %s, loan_time = %s WHERE user_id = %s", (loan_amount, loan_time, user_id))
    conn.commit()
    cursor.close()
    conn.close()

# ================= PEKERJAAN (JOB) ================= #
