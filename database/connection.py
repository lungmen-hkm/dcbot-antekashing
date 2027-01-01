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
        last_work INT DEFAULT 0,
        last_rejected INT DEFAULT 0
    )
    """)

    cols = [
        "loan_amount BIGINT DEFAULT 0", 
        "loan_time INT DEFAULT 0", 
        "last_bet_time INT DEFAULT 0",
        "job VARCHAR(20) DEFAULT NULL",
        "last_work INT DEFAULT 0",
        "last_rejected INT DEFAULT 0"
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

    now = int(time.time())
    real_companies = [
        ('NVDA', 'NVIDIA Corporation', 130, 130, now),
        ('GOOG', 'Alphabet Inc. (Google)', 175, 175, now),
        ('AAPL', 'Apple Inc.', 220, 220, now),
        ('MSFT', 'Microsoft Corporation', 420, 420, now),
        ('AMZN', 'Amazon.com, Inc.', 180, 180, now)
    ]
    cursor.executemany(
        "INSERT IGNORE INTO companies (code, name, price, last_price, last_update) VALUES (%s, %s, %s, %s, %s)",
        real_companies
    )

    conn.commit()
    cursor.close()
    conn.close()

init_db()
