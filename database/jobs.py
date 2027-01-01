from .connection import get_connection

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

def set_rejected_cooldown(user_id, now):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET last_rejected = %s WHERE user_id = %s", (now, user_id))
    conn.commit()
    cursor.close()
    conn.close()

# ==================================================== #
