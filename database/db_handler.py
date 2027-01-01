import mysql.connector
from mysql.connector import pooling
import os
import time
from dotenv import load_dotenv

load_dotenv()

dbconfig = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "discord_bot"),
    "port": int(os.getenv("DB_PORT", 3306))
}

connection_pool = mysql.connector.pooling.MySQLConnectionPool(
    pool_name="mypool",
    pool_size=5,
    **dbconfig
)

def get_connection():
    return connection_pool.get_connection()

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id VARCHAR(32) PRIMARY KEY,
        balance BIGINT DEFAULT 0,
        last_daily INT DEFAULT 0,
        loan_amount BIGINT DEFAULT 0,
        loan_time INT DEFAULT 0,
        last_bet_time INT DEFAULT 0,
        job VARCHAR(20) DEFAULT NULL,
        last_work INT DEFAULT 0
    )
    """)

    cols = [
        "loan_amount BIGINT DEFAULT 0", 
        "loan_time INT DEFAULT 0", 
        "last_bet_time INT DEFAULT 0",
        "job VARCHAR(20) DEFAULT NULL",
        "last_work INT DEFAULT 0"
    ]
    for col in cols:
        try:
            cursor.execute(f"ALTER TABLE users ADD COLUMN {col}")
        except Exception:
            pass

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS matches (
        id INT AUTO_INCREMENT PRIMARY KEY,
        team_a VARCHAR(50) NOT NULL,
        team_b VARCHAR(50) NOT NULL,
        odds_a FLOAT NOT NULL,
        odds_b FLOAT NOT NULL,
        odds_draw FLOAT DEFAULT 3.0,
        status VARCHAR(20) DEFAULT 'OPEN',
        winner VARCHAR(10) DEFAULT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS bets (
        id INT AUTO_INCREMENT PRIMARY KEY,
        match_id INT NOT NULL,
        user_id VARCHAR(32) NOT NULL,
        choice VARCHAR(10) NOT NULL,
        amount BIGINT NOT NULL,
        FOREIGN KEY (match_id) REFERENCES matches(id) ON DELETE CASCADE
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS companies (
        code VARCHAR(10) PRIMARY KEY,
        name VARCHAR(50) NOT NULL,
        price INT NOT NULL,
        last_price INT NOT NULL,
        last_update INT NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS portfolios (
        user_id VARCHAR(32) NOT NULL,
        company_code VARCHAR(10) NOT NULL,
        shares INT NOT NULL DEFAULT 0,
        PRIMARY KEY (user_id, company_code)
    )
    """)

    cursor.execute("TRUNCATE TABLE companies")
    now = int(time.time())
    real_companies = [
        ('NVDA', 'NVIDIA Corporation', 130, 130, now),
        ('GOOG', 'Alphabet Inc. (Google)', 175, 175, now),
        ('AAPL', 'Apple Inc.', 220, 220, now),
        ('MSFT', 'Microsoft Corporation', 420, 420, now),
        ('AMZN', 'Amazon.com, Inc.', 180, 180, now)
    ]
    cursor.executemany(
        "INSERT INTO companies (code, name, price, last_price, last_update) VALUES (%s, %s, %s, %s, %s)",
        real_companies
    )

    conn.commit()
    cursor.close()
    conn.close()

init_db()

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

def set_user_job(user_id, job):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET job = %s WHERE user_id = %s", (job, user_id))
    conn.commit()
    cursor.close()
    conn.close()

def update_work(user_id, new_balance, now):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET balance = %s, last_work = %s WHERE user_id = %s", (new_balance, now, user_id))
    conn.commit()
    cursor.close()
    conn.close()

# ==================================================== #

def check_and_apply_bet_cooldown(user_id):
    user = get_user(user_id)
    if not user: return False, 0, 0

    loan_amount = user["loan_amount"]
    loan_time = user["loan_time"]
    last_bet_time = user["last_bet_time"]
    now = int(time.time())

    five_days_sec = 24 * 3600

    if loan_amount > 0 and (now - loan_time) > five_days_sec:
        time_since_last_bet = now - last_bet_time
        if time_since_last_bet < 3600:
            return True, 3600 - time_since_last_bet, loan_amount
        else:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET last_bet_time = %s WHERE user_id = %s", (now, user_id))
            conn.commit()
            cursor.close()
            conn.close()
            return False, 0, loan_amount

    return False, 0, 0

def update_stock_price_in_db(code, current_price, prev_close):
    conn = get_connection()
    cursor = conn.cursor()
    now = int(time.time())
    cursor.execute(
        "UPDATE companies SET last_price = %s, price = %s, last_update = %s WHERE code = %s",
        (prev_close, current_price, now, code)
    )
    conn.commit()
    cursor.close()
    conn.close()

def get_companies():
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM companies")
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows

def get_portfolio(user_id):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
    SELECT p.company_code, p.shares, c.name, c.price 
    FROM portfolios p 
    JOIN companies c ON p.company_code = c.code 
    WHERE p.user_id = %s AND p.shares > 0
    """, (user_id,))
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return rows

def buy_shares(user_id, company_code, shares_count):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM companies WHERE code = %s", (company_code,))
    comp = cursor.fetchone()

    if not comp:
        cursor.close()
        conn.close()
        return False, "Kode saham gak ditemukan kocak!"

    total_cost = comp["price"] * shares_count
    user = get_user(user_id)
    cur_bal = user["balance"] if user else 0

    if cur_bal < total_cost:
        cursor.close()
        conn.close()
        return False, f"Murjilis lu gak cukup! Butuh **{total_cost}**, dompet lu cuma ada **{cur_bal}**."

    update_balance(user_id, cur_bal - total_cost)

    cursor.execute("SELECT shares FROM portfolios WHERE user_id = %s AND company_code = %s", (user_id, company_code))
    existing = cursor.fetchone()

    if existing:
        new_shares = existing["shares"] + shares_count
        cursor.execute("UPDATE portfolios SET shares = %s WHERE user_id = %s AND company_code = %s", (new_shares, user_id, company_code))
    else:
        cursor.execute("INSERT INTO portfolios (user_id, company_code, shares) VALUES (%s, %s, %s)", (user_id, company_code, shares_count))

    conn.commit()
    cursor.close()
    conn.close()
    return True, f"Sukses ngebeli **{shares_count} lembar** saham **{comp['name']} ({company_code})** seharga **{total_cost} murjilis**!"

def sell_shares(user_id, company_code, shares_count):
    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT shares FROM portfolios WHERE user_id = %s AND company_code = %s", (user_id, company_code))
    port = cursor.fetchone()

    if not port or port["shares"] < shares_count:
        cursor.close()
        conn.close()
        return False, "Lu gak punya saham sebanyak itu buat dijual!"

    cursor.execute("SELECT * FROM companies WHERE code = %s", (company_code,))
    comp = cursor.fetchone()

    total_revenue = comp["price"] * shares_count
    user = get_user(user_id)
    cur_bal = user["balance"] if user else 0

    new_shares = port["shares"] - shares_count
    cursor.execute("UPDATE portfolios SET shares = %s WHERE user_id = %s AND company_code = %s", (new_shares, user_id, company_code))

    update_balance(user_id, cur_bal + total_revenue)

    conn.commit()
    cursor.close()
    conn.close()
    return True, f"Sukses ngejual **{shares_count} lembar** saham **{comp['name']}**! Lu dapet **+{total_revenue} murjilis**!"
