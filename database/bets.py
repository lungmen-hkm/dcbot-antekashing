import time
from .connection import get_connection
from .users import get_user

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
