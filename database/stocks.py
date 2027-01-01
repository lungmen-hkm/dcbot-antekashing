import time
from .connection import get_connection
from .users import get_user, update_balance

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
