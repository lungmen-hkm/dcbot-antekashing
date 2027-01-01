import random
from collections import Counter
import itertools

# ==================== HELPER KARTU ==================== #

SUITS = ["♠️", "♥️", "♦️", "♣️"]
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]

def get_deck():
    deck = [{"rank": r, "suit": s} for s in SUITS for r in RANKS]
    random.shuffle(deck)
    return deck

def format_card(card):
    return f"[{card['rank']}{card['suit']}]"

def card_value_hl(card):
    if card["rank"] == "A": return 1
    if card["rank"] == "J": return 11
    if card["rank"] == "Q": return 12
    if card["rank"] == "K": return 13
    return int(card["rank"])

def calculate_bj_score(hand):
    score = 0
    aces = 0
    for card in hand:
        r = card["rank"]
        if r in ["J", "Q", "K"]:
            score += 10
        elif r == "A":
            aces += 1
            score += 11
        else:
            score += int(r)
    
    while score > 21 and aces > 0:
        score -= 10
        aces -= 1
    return score

HAND_NAMES = {
    9: "Straight Flush 👑",
    8: "Four of a Kind 🃏",
    7: "Full House 🏠",
    6: "Flush 🌊",
    5: "Straight 📐",
    4: "Three of a Kind 🎲",
    3: "Two Pair ✌️",
    2: "One Pair 🃏",
    1: "High Card 📄"
}

def card_val(card):
    r = card["rank"]
    if r == "A": return 14
    if r == "K": return 13
    if r == "Q": return 12
    if r == "J": return 11
    return int(r)

def eval_5_cards(cards):
    vals = sorted([card_val(c) for c in cards], reverse=True)
    suits = [c['suit'] for c in cards]
    is_flush = len(set(suits)) == 1

    is_straight = False
    straight_high = 0
    unique_vals = sorted(list(set(vals)), reverse=True)
    if len(unique_vals) == 5:
        if unique_vals[0] - unique_vals[4] == 4:
            is_straight = True
            straight_high = unique_vals[0]
        elif unique_vals == [14, 5, 4, 3, 2]:
            is_straight = True
            straight_high = 5

    counts = Counter(vals)
    by_freq = sorted(counts.items(), key=lambda x: (x[1], x[0]), reverse=True)
    freqs = [c[1] for c in by_freq]
    freq_vals = [c[0] for c in by_freq]

    if is_straight and is_flush: return (9, [straight_high])
    if freqs == [4, 1]: return (8, freq_vals)
    if freqs == [3, 2]: return (7, freq_vals)
    if is_flush: return (6, vals)
    if is_straight: return (5, [straight_high])
    if freqs == [3, 1, 1]: return (4, freq_vals)
    if freqs == [2, 2, 1]: return (3, freq_vals)
    if freqs == [2, 1, 1, 1]: return (2, freq_vals)
    return (1, vals)

def evaluate_best_hand(seven_cards):
    best_score = (-1, [])
    for combo in itertools.combinations(seven_cards, 5):
        score = eval_5_cards(combo)
        if score > best_score:
            best_score = score
    return best_score
