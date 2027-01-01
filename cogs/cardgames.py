import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import discord
from discord.ext import commands
import random
import asyncio
import itertools
from collections import Counter
from database import db_handler

# ==================== HELPER KARTU ==================== #

SUITS = ["♠️", "♥️", "♦️", "♣️"]
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]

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


# ==================== MULTIPLAYER BLACKJACK UI ==================== #

class BJLobbyView(discord.ui.View):
    def __init__(self, host: discord.User, bet: int, cog):
        super().__init__(timeout=30)
        self.host = host
        self.bet = bet
        self.cog = cog
        self.players = [host]

    @discord.ui.button(label="➕ JOIN", style=discord.ButtonStyle.success)
    async def join_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        user = interaction.user
        if user in self.players:
            return await interaction.response.send_message("Lu udah gabung di meja ini kocak!", ephemeral=True)

        if len(self.players) >= 5:
            return await interaction.response.send_message("Meja udah penuh! (Max 5 player)", ephemeral=True)

        u = db_handler.get_user(str(user.id))
        cur_bal = u["balance"] if u else 0

        if cur_bal < self.bet:
            return await interaction.response.send_message(f"Saldo lu gak cukup buat taruhan **{self.bet} murjilis**!", ephemeral=True)

        db_handler.update_balance(str(user.id), cur_bal - self.bet)
        self.players.append(user)

        embed = self.build_lobby_embed()
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="🚀 MULAI", style=discord.ButtonStyle.primary)
    async def start_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.host.id:
            return await interaction.response.send_message("Cuma Host yang bisa mulai gamenya!", ephemeral=True)

        self.stop()
        await self.cog.start_multiplayer_bj_game(interaction, self.players, self.bet)

    def build_lobby_embed(self):
        plist = "\n".join([f"{i+1}. {p.mention}" for i, p in enumerate(self.players)])
        embed = discord.Embed(
            title="🃏 MEJA BLACKJACK MULTIPLAYER",
            description=f"Host: {self.host.mention}\nTaruhan: **{self.bet} murjilis** / pemain\n\n**Pemain di Meja ({len(self.players)}/5):**\n{plist}\n\nKlik **JOIN MEJA** buat ikutan tanding!",
            color=discord.Color.gold()
        )
        embed.set_footer(text="Host bisa klik 'MULAI MAIN' kapan saja!")
        return embed


class BJMultiGameView(discord.ui.View):
    def __init__(self, players, bet, deck):
        super().__init__(timeout=120)
        self.players = players
        self.bet = bet
        self.deck = deck
        self.current_turn_index = 0
        self.game_over = False

        self.player_hands = {p.id: [self.deck.pop(), self.deck.pop()] for p in players}
        self.dealer_hand = [self.deck.pop(), self.deck.pop()]
        self.player_status = {p.id: "playing" for p in players}

    def get_current_player(self):
        return self.players[self.current_turn_index]

    def build_game_embed(self, final=False):
        d_score = calculate_bj_score(self.dealer_hand)
        if final:
            d_cards = " ".join([format_card(c) for c in self.dealer_hand])
            d_desc = f"**Dealer [{d_score}]**\n{d_cards}"
        else:
            d_cards = f"{format_card(self.dealer_hand[0])} [❓]"
            d_desc = f"**Dealer**\n{d_cards}"

        p_desc = ""
        for p in self.players:
            hand = self.player_hands[p.id]
            score = calculate_bj_score(hand)
            cards = " ".join([format_card(c) for c in hand])
            st = self.player_status[p.id]

            if st == "bust":
                status_icon = "💥 BUST (>21)"
            elif st == "stand":
                status_icon = "🛑 STAND"
            else:
                status_icon = "🎲 LAGI MIKIR..."

            is_turn = "👉 " if (not final and p == self.get_current_player()) else ""
            p_desc += f"{is_turn}**{p.display_name} [{score}]** — {status_icon}\n{cards}\n\n"

        embed = discord.Embed(
            title="BLACKJACK",
            description=f"{d_desc}\n\n─────────────────\n{p_desc}",
            color=discord.Color.blue() if not final else discord.Color.green()
        )
        if not final:
            embed.set_footer(text=f"Giliran: {self.get_current_player().display_name} • Taruhan: {self.bet} murjilis")
        return embed

    def next_turn(self):
        self.current_turn_index += 1
        if self.current_turn_index >= len(self.players):
            self.game_over = True

    @discord.ui.button(label="👊 HIT", style=discord.ButtonStyle.primary)
    async def hit_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        cur_p = self.get_current_player()
        if interaction.user.id != cur_p.id:
            return await interaction.response.send_message("Sabar kocak! Belum giliran lu!", ephemeral=True)

        hand = self.player_hands[cur_p.id]
        hand.append(self.deck.pop())
        score = calculate_bj_score(hand)

        if score > 21:
            self.player_status[cur_p.id] = "bust"
            self.next_turn()

        if self.game_over:
            await self.finish_game(interaction)
        else:
            embed = self.build_game_embed()
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="🛑 STAND", style=discord.ButtonStyle.danger)
    async def stand_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        cur_p = self.get_current_player()
        if interaction.user.id != cur_p.id:
            return await interaction.response.send_message("Sabar kocak! Belum giliran lu!", ephemeral=True)

        self.player_status[cur_p.id] = "stand"
        self.next_turn()

        if self.game_over:
            await self.finish_game(interaction)
        else:
            embed = self.build_game_embed()
            await interaction.response.edit_message(embed=embed, view=self)

    async def finish_game(self, interaction: discord.Interaction):
        for b in self.children: b.disabled = True

        while calculate_bj_score(self.dealer_hand) < 17:
            self.dealer_hand.append(self.deck.pop())

        d_score = calculate_bj_score(self.dealer_hand)

        result_msg = "🏁 **HASIL AKHIR PERTANDINGAN:**\n"
        for p in self.players:
            p_score = calculate_bj_score(self.player_hands[p.id])
            u = db_handler.get_user(str(p.id))
            cur_bal = u["balance"] if u else 0

            if self.player_status[p.id] == "bust":
                result_msg += f"💥 {p.mention} — **RUNGKAD!** (Bust >21)\n"
            elif d_score > 21:
                payout = self.bet * 2
                db_handler.update_balance(str(p.id), cur_bal + payout)
                result_msg += f"🎉 {p.mention} — **MENANG!** (Dealer Bust) (+{payout} murjilis)\n"
            elif p_score > d_score:
                payout = self.bet * 2
                db_handler.update_balance(str(p.id), cur_bal + payout)
                result_msg += f"🎉 {p.mention} — **MENANG!** ({p_score} vs {d_score}) (+{payout} murjilis)\n"
            elif p_score < d_score:
                result_msg += f"💥 {p.mention} — **KALAH!** ({p_score} vs {d_score})\n"
            else:
                db_handler.update_balance(str(p.id), cur_bal + self.bet)
                result_msg += f"🤝 {p.mention} — **SERI!** (Modal dikembaliin)\n"

        embed = self.build_game_embed(final=True)
        embed.add_field(name="───────────────", value=result_msg, inline=False)
        await interaction.response.edit_message(embed=embed, view=self)

# ==================== HIGH-LOW UI ==================== #

class HighLowView(discord.ui.View):
    mult_table = {1: 1.4, 2: 1.9, 3: 2.6, 4: 3.5, 5: 5.0}

    def __init__(self, user_id: int, bet: int):
        super().__init__(timeout=90)
        self.user_id = user_id
        self.bet = bet
        self.deck = get_deck()
        self.history = [self.deck.pop()]
        self.streak = 0
        self.active = True

    def get_current_mult(self):
        if self.streak == 0: return 1.0
        return self.mult_table.get(self.streak, 5.0 + (self.streak - 5) * 2.0)

    def build_embed(self, status=""):
        cards_str = " ➔ ".join([format_card(c) for c in self.history])
        cur_card = self.history[-1]
        cur_mult = self.get_current_mult()
        potential = int(self.bet * cur_mult)

        embed = discord.Embed(
            title="🎴 HIGH-LOW (TEBAK KARTU)",
            description=f"Kartu Sekarang: {format_card(cur_card)} (Val: {card_value_hl(cur_card)})\n\n**Riwayat:**\n{cards_str}\n\n"
                        f"🔥 **Streak:** {self.streak}x | **Multiplier:** {cur_mult}x\n💰 **Potential Cashout:** {potential} murjilis\n\n{status}",
            color=discord.Color.gold()
        )
        return embed

    async def handle_guess(self, interaction: discord.Interaction, guess: str):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Ini game orang lain kocak!", ephemeral=True)

        old_card = self.history[-1]
        new_card = self.deck.pop()
        self.history.append(new_card)

        old_val = card_value_hl(old_card)
        new_val = card_value_hl(new_card)

        is_correct = False
        if guess == "higher" and new_val > old_val: is_correct = True
        elif guess == "lower" and new_val < old_val: is_correct = True
        elif guess == "same" and new_val == old_val: is_correct = True

        if is_correct:
            self.streak += 1
            if guess == "same": self.streak += 2
            
            cur_mult = self.get_current_mult()
            potential = int(self.bet * cur_mult)
            self.cashout_btn.disabled = False
            self.cashout_btn.label = f"💰 CASH OUT ({potential} murjilis)"

            embed = self.build_embed(status="✅ **TEBAKAN BENER!** Tebak lagi atau CASH OUT!")
            await interaction.response.edit_message(embed=embed, view=self)
        else:
            self.active = False
            for b in self.children: b.disabled = True
            embed = self.build_embed(status=f"💥 **TEBAKAN SALAH!** Kartunya ternyata {format_card(new_card)}.\nTaruhan **{self.bet} murjilis** lu melayang!")
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="☝️ HIGHER", style=discord.ButtonStyle.primary, row=0)
    async def higher_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.handle_guess(interaction, "higher")

    @discord.ui.button(label="👇 LOWER", style=discord.ButtonStyle.primary, row=0)
    async def lower_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.handle_guess(interaction, "lower")

    @discord.ui.button(label="🎯 SAME", style=discord.ButtonStyle.secondary, row=0)
    async def same_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.handle_guess(interaction, "same")

    @discord.ui.button(label="💰 CASH OUT", style=discord.ButtonStyle.success, row=1, disabled=True)
    async def cashout_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bikin room sendiri kocak!", ephemeral=True)

        self.active = False
        for b in self.children: b.disabled = True

        cur_mult = self.get_current_mult()
        payout = int(self.bet * cur_mult)

        u = db_handler.get_user(str(self.user_id))
        cur_bal = u["balance"] if u else 0
        db_handler.update_balance(str(self.user_id), cur_bal + payout)

        embed = self.build_embed(status=f"🎉 **CASH OUT BERHASIL!** Lu mengamankan **+{payout} murjilis** ({cur_mult}x)!")
        await interaction.response.edit_message(embed=embed, view=self)

# ==================== BACCARAT CASINO UI ==================== #

class BaccaratChoiceView(discord.ui.View):
    def __init__(self, user_id: int, bet: int):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.bet = bet
        self.choice = None

    @discord.ui.button(label="🔵 PLAYER (2x)", style=discord.ButtonStyle.primary)
    async def player_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bikin meja baccarat sendiri kocak!", ephemeral=True)
        self.choice = "player"
        self.stop()
        await self.play_baccarat(interaction)

    @discord.ui.button(label="🔴 BANKER (1.95x)", style=discord.ButtonStyle.danger)
    async def banker_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bikin meja baccarat sendiri kocak!", ephemeral=True)
        self.choice = "banker"
        self.stop()
        await self.play_baccarat(interaction)

    @discord.ui.button(label="🟢 TIE / SERI (9x)", style=discord.ButtonStyle.success)
    async def tie_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Bikin meja baccarat sendiri kocak!", ephemeral=True)
        self.choice = "tie"
        self.stop()
        await self.play_baccarat(interaction)

    async def play_baccarat(self, interaction: discord.Interaction):
        for b in self.children: b.disabled = True
        deck = get_deck()

        p_hand = [deck.pop(), deck.pop()]
        b_hand = [deck.pop(), deck.pop()]

        def bac_score(hand):
            val = 0
            for c in hand:
                r = c["rank"]
                if r in ["10", "J", "Q", "K"]: val += 0
                elif r == "A": val += 1
                else: val += int(r)
            return val % 10

        p_score = bac_score(p_hand)
        b_score = bac_score(b_hand)

        if p_score < 8 and b_score < 8:
            if p_score <= 5:
                p_hand.append(deck.pop())
                p_score = bac_score(p_hand)
            if b_score <= 5:
                b_hand.append(deck.pop())
                b_score = bac_score(b_hand)

        p_cards = " ".join([format_card(c) for c in p_hand])
        b_cards = " ".join([format_card(c) for c in b_hand])

        if p_score > b_score:
            winner = "player"
            win_title = "🔵 PLAYER MENANG!"
        elif b_score > p_score:
            winner = "banker"
            win_title = "🔴 BANKER MENANG!"
        else:
            winner = "tie"
            win_title = "🟢 SERI / TIE!"

        u = db_handler.get_user(str(self.user_id))
        cur_bal = u["balance"] if u else 0

        if self.choice == winner:
            if winner == "player": payout = int(self.bet * 2)
            elif winner == "banker": payout = int(self.bet * 1.95)
            else: payout = int(self.bet * 9)

            db_handler.update_balance(str(self.user_id), cur_bal + payout)
            result_text = f"🎉 **HOKI PARAH!** Tebakan lu **{self.choice.upper()}** bener!\nDapet **+{payout} murjilis**!"
            color = discord.Color.green()
        elif winner == "tie" and self.choice in ["player", "banker"]:
            db_handler.update_balance(str(self.user_id), cur_bal + self.bet)
            result_text = f"🤝 **SERI / PUSH!** Karena hasil akhir Seri, taruhan **{self.bet} murjilis** lu dikembaliin."
            color = discord.Color.gold()
        else:
            result_text = f"💥 **RUNGKAD!** Lu tebak **{self.choice.upper()}**, padahal yang menang **{winner.upper()}**.\nMelayang dah **-{self.bet} murjilis**!"
            color = discord.Color.red()

        embed = discord.Embed(
            title=f"🏛️ BACCARAT CASINO — {win_title}",
            description=f"🔵 **Player [{p_score}]**: {p_cards}\n🔴 **Banker [{b_score}]**: {b_cards}\n\n{result_text}",
            color=color
        )
        embed.set_footer(text=f"Pilihan Lu: {self.choice.upper()} | Taruhan: {self.bet} murjilis")
        await interaction.response.edit_message(embed=embed, view=self)

# ==================== HELPER & EVALUATOR POKER ==================== #

SUITS = ["♠️", "♥️", "♦️", "♣️"]
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]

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

def get_deck():
    deck = [{"rank": r, "suit": s} for s in SUITS for r in RANKS]
    random.shuffle(deck)
    return deck

def format_card(card):
    return f"[{card['rank']}{card['suit']}]"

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

# ==================== RAISE MODAL ==================== #

class RaiseModal(discord.ui.Modal, title="🚀 RAISE TARUHAN"):
    amount_input = discord.ui.TextInput(
        label="Total Bet Baru (Lebih tinggi dari bet meja)",
        placeholder="Masukkan angka...",
        min_length=1,
        max_length=10
    )

    def __init__(self, game_view, min_raise, max_raise):
        super().__init__()
        self.game_view = game_view
        self.min_raise = min_raise
        self.max_raise = max_raise
        self.amount_input.placeholder = f"Min: {min_raise} | Max: {max_raise}"

    async def on_submit(self, interaction: discord.Interaction):
        val_str = self.amount_input.value.strip()
        if not val_str.isdigit():
            return await interaction.response.send_message("Masukkan angka yang bener kocak!", ephemeral=True)
        
        target_bet = int(val_str)
        user_id = interaction.user.id
        current_bet = self.game_view.round_bets[user_id]
        stack = self.game_view.stacks[user_id]
        diff = target_bet - current_bet

        if target_bet < self.min_raise:
            return await interaction.response.send_message(f"Raise minimal harus **{self.min_raise} murjilis**!", ephemeral=True)
        
        if diff > stack:
            return await interaction.response.send_message(f"Stack chip lu gak cukup! Maksimal total bet lu **{current_bet + stack}**.", ephemeral=True)

        await self.game_view.process_action(interaction, "RAISE", amount=target_bet)


# ==================== POKER LOBBY VIEW ==================== #

class PokerLobbyView(discord.ui.View):
    def __init__(self, host: discord.User, bet: int, cog):
        super().__init__(timeout=45)
        self.host = host
        self.bet = bet
        self.cog = cog
        self.players = [host]
        self.started = False
        self.message = None

    async def on_timeout(self):
        if not self.started:
            for p in self.players:
                u = db_handler.get_user(str(p.id))
                if u:
                    db_handler.update_balance(str(p.id), u["balance"] + self.bet)
            for b in self.children:
                b.disabled = True
            if self.message:
                embed = discord.Embed(
                    title="♠️ MEJA POKER DITUTUP",
                    description="Lobby dibatalkan karena timeout. Taruhan semua player udah dibalikin.",
                    color=discord.Color.red()
                )
                try:
                    await self.message.edit(embed=embed, view=self)
                except Exception:
                    pass

    @discord.ui.button(label="➕ JOIN POKER", style=discord.ButtonStyle.success)
    async def join_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        user = interaction.user
        if user in self.players:
            return await interaction.response.send_message("Lu udah di meja kocak!", ephemeral=True)

        if len(self.players) >= 5:
            return await interaction.response.send_message("Meja Poker Penuh! (Max 5 Player)", ephemeral=True)

        u = db_handler.get_user(str(user.id))
        cur_bal = u["balance"] if u else 0

        if cur_bal < self.bet:
            return await interaction.response.send_message(f"Saldo lu gak cukup buat buy-in **{self.bet} murjilis**!", ephemeral=True)

        db_handler.update_balance(str(user.id), cur_bal - self.bet)
        self.players.append(user)

        embed = self.build_embed()
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="🚀 MULAI GAME", style=discord.ButtonStyle.primary)
    async def start_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.host.id:
            return await interaction.response.send_message("Cuma Host yang bisa mulai!", ephemeral=True)

        if len(self.players) < 2:
            return await interaction.response.send_message("Minimal butuh 2 player buat main Poker!", ephemeral=True)

        self.started = True
        self.stop()
        await self.cog.start_poker_game(interaction, self.players, self.bet)

    def build_embed(self):
        plist = "\n".join([f"{i+1}. {p.mention}" for i, p in enumerate(self.players)])
        embed = discord.Embed(
            title="♠️ MEJA TEXAS HOLD'EM POKER",
            description=f"Host: {self.host.mention}\nBuy-in Pot: **{self.bet} murjilis** / player\nTotal Pot Awal: **{self.bet * len(self.players)} murjilis**\n\n**Player di Meja ({len(self.players)}/5):**\n{plist}\n\nKlik **JOIN POKER** buat gabung!",
            color=discord.Color.dark_green()
        )
        return embed


# ==================== POKER GAME VIEW (FULL MECHANICS) ==================== #

class PokerGameView(discord.ui.View):
    def __init__(self, players, buy_in, deck):
        super().__init__(timeout=300)
        self.players = players
        self.buy_in = buy_in
        self.deck = deck

        # State player
        self.stacks = {p.id: buy_in for p in players}
        self.round_bets = {p.id: 0 for p in players}
        self.hole_cards = {p.id: [self.deck.pop(), self.deck.pop()] for p in players}
        self.folded = set()
        self.all_in = set()

        # State Meja
        self.community_cards = [self.deck.pop(), self.deck.pop(), self.deck.pop(), self.deck.pop(), self.deck.pop()]
        self.phase = 0  # 0: Pre-Flop, 1: Flop, 2: Turn, 3: River
        self.main_pot = 0
        self.highest_bet = 0
        self.current_turn_idx = 0
        self.acted_this_round = set()
        self.finished = False

    def get_current_player(self):
        return self.players[self.current_turn_idx]

    def advance_turn(self):
        num_players = len(self.players)
        for _ in range(num_players):
            self.current_turn_idx = (self.current_turn_idx + 1) % num_players
            p = self.players[self.current_turn_idx]
            if p.id not in self.folded and p.id not in self.all_in:
                return

    def is_round_complete(self):
        active_players = [p for p in self.players if p.id not in self.folded]
        if len(active_players) <= 1:
            return True

        can_act = [p for p in active_players if p.id not in self.all_in]
        if not can_act:
            return True

        all_acted = all(p.id in self.acted_this_round for p in can_act)
        bets_matched = all(self.round_bets[p.id] == self.highest_bet for p in can_act)
        return all_acted and bets_matched

    def next_phase(self):
        for pid, bet in self.round_bets.items():
            self.main_pot += bet
            self.round_bets[pid] = 0

        self.highest_bet = 0
        self.acted_this_round.clear()
        self.phase += 1

        self.current_turn_idx = 0
        p = self.players[self.current_turn_idx]
        if p.id in self.folded or p.id in self.all_in:
            self.advance_turn()

    async def on_timeout(self):
        if not self.finished:
            self.finished = True
            active = [p for p in self.players if p.id not in self.folded]
            if active:
                total_left = self.main_pot + sum(self.round_bets.values())
                share = int(total_left / len(active))
                for p in self.players:
                    u = db_handler.get_user(str(p.id))
                    if u:
                        refund = self.stacks[p.id] + (share if p.id not in self.folded else 0)
                        db_handler.update_balance(str(p.id), u["balance"] + refund)

    def build_embed(self, last_action_text="", finished=False):
        if finished:
            phase_name = "GAME SELESAI 🏁"
            comm_str = " ".join([format_card(c) for c in self.community_cards])
        else:
            if self.phase == 0:
                comm_str = "[❓] [❓] [❓]  [❓]  [❓]"
                phase_name = "PRE-FLOP"
            elif self.phase == 1:
                comm_str = " ".join([format_card(c) for c in self.community_cards[:3]]) + "  [❓]  [❓]"
                phase_name = "FLOP"
            elif self.phase == 2:
                comm_str = " ".join([format_card(c) for c in self.community_cards[:4]]) + "  [❓]"
                phase_name = "TURN"
            else:
                comm_str = " ".join([format_card(c) for c in self.community_cards])
                phase_name = "RIVER"

        total_current_pot = self.main_pot + sum(self.round_bets.values())

        p_status = ""
        curr_p = self.get_current_player()
        for p in self.players:
            pid = p.id
            stack = self.stacks[pid]
            bet = self.round_bets[pid]

            if pid in self.folded:
                p_status += f"🏳️ **{p.display_name}** — FOLD\n"
            elif pid in self.all_in:
                p_status += f"🔥 **{p.display_name}** — ALL-IN (Bet: {bet})\n"
            else:
                turn_mark = "👉 " if (p.id == curr_p.id and not finished) else "   "
                p_status += f"{turn_mark}😎 **{p.display_name}** — Chip: `{stack}` | Bet Ronde Ini: `{bet}`\n"

        embed = discord.Embed(
            title=f"♠️ POKER — {phase_name}",
            description=f"💰 **Total Pot Meja:** `{total_current_pot}` murjilis\n"
                        f"📊 **Bet Tertinggi Ronde Ini:** `{self.highest_bet}`\n\n"
                        f"**Kartu Meja (Community):**\n{comm_str}\n\n"
                        f"─────────────────\n**Status Pemain:**\n{p_status}",
            color=discord.Color.gold() if finished else discord.Color.green()
        )

        if last_action_text:
            embed.add_field(name="📢 Aksi Terakhir", value=last_action_text, inline=False)

        if not finished:
            embed.set_footer(text=f"Giliran: {curr_p.display_name} | Klik '👁️ CEK KARTU GUE' buat intip kartu!")
        else:
            embed.set_footer(text="Permainan telah berakhir.")

        return embed

    async def process_action(self, interaction: discord.Interaction, action: str, amount: int = 0):
        user = interaction.user
        curr_p = self.get_current_player()

        if user.id != curr_p.id:
            return await interaction.response.send_message("Sabar kocak, belum giliran lu!", ephemeral=True)

        user_id = user.id
        curr_bet = self.round_bets[user_id]
        stack = self.stacks[user_id]
        action_desc = ""

        if action == "CHECK":
            if curr_bet < self.highest_bet:
                return await interaction.response.send_message("Gak bisa Check! Bet lawan lebih tinggi, lu harus Call atau Raise.", ephemeral=True)
            self.acted_this_round.add(user_id)
            action_desc = f"**{user.display_name}** memilih **CHECK**."

        elif action == "CALL":
            diff = self.highest_bet - curr_bet
            if diff <= 0:
                return await interaction.response.send_message("Bet udah sama, tinggal CHECK aja!", ephemeral=True)
            
            actual_call = min(diff, stack)
            self.stacks[user_id] -= actual_call
            self.round_bets[user_id] += actual_call
            self.acted_this_round.add(user_id)

            if self.stacks[user_id] == 0:
                self.all_in.add(user_id)
                action_desc = f"**{user.display_name}** **ALL-IN CALL** (`+{actual_call}`)!"
            else:
                action_desc = f"**{user.display_name}** **CALL** (`+{actual_call}`)."

        elif action == "RAISE":
            diff = amount - curr_bet
            self.stacks[user_id] -= diff
            self.round_bets[user_id] += amount
            self.highest_bet = amount
            self.acted_this_round.clear()
            self.acted_this_round.add(user_id)

            if self.stacks[user_id] == 0:
                self.all_in.add(user_id)
                action_desc = f"**{user.display_name}** **ALL-IN RAISE** ke `{amount}`!"
            else:
                action_desc = f"**{user.display_name}** **RAISE** bet ke `{amount}`!"

        elif action == "FOLD":
            self.folded.add(user_id)
            action_desc = f"**{user.display_name}** memilih **FOLD** (Nyerah)."

        active_players = [p for p in self.players if p.id not in self.folded]
        if len(active_players) == 1:
            return await self.end_game_by_fold(interaction, active_players[0], action_desc)

        if self.is_round_complete():
            self.next_phase()

            can_act = [p for p in active_players if p.id not in self.all_in]
            if self.phase >= 4 or len(can_act) <= 1:
                return await self.showdown(interaction, action_desc)

        else:
            self.advance_turn()

        embed = self.build_embed(last_action_text=action_desc)
        await interaction.response.edit_message(embed=embed, view=self)

    async def end_game_by_fold(self, interaction: discord.Interaction, winner: discord.User, action_desc: str):
        self.finished = True
        for b in self.children: b.disabled = True
        self.stop()

        total_pot = self.main_pot + sum(self.round_bets.values())
        
        for p in self.players:
            u = db_handler.get_user(str(p.id))
            cur_bal = u["balance"] if u else 0
            winnings = total_pot if p.id == winner.id else 0
            refund = self.stacks[p.id] + winnings
            db_handler.update_balance(str(p.id), cur_bal + refund)

        embed = self.build_embed(last_action_text=action_desc, finished=True)
        embed.add_field(
            name="🏆 PEMENANG TUNGGAL!",
            value=f"Semua lawan FOLD! {winner.mention} menyapu bersih seluruh **Pot {total_pot} murjilis**!",
            inline=False
        )
        await interaction.response.edit_message(embed=embed, view=self)

    async def showdown(self, interaction: discord.Interaction, action_desc: str):
        self.finished = True
        for b in self.children: b.disabled = True
        self.stop()

        total_pot = self.main_pot + sum(self.round_bets.values())
        active_players = [p for p in self.players if p.id not in self.folded]

        best_rank = (-1, [])
        winners = []
        summary_text = ""

        for p in active_players:
            seven_cards = self.hole_cards[p.id] + self.community_cards
            score = evaluate_best_hand(seven_cards)
            c_str = " ".join([format_card(c) for c in self.hole_cards[p.id]])
            hand_title = HAND_NAMES[score[0]]

            summary_text += f"👤 {p.mention}: {c_str} ➔ **{hand_title}**\n"

            if score > best_rank:
                best_rank = score
                winners = [p]
            elif score == best_rank:
                winners.append(p)

        split_pot = int(total_pot / len(winners))

        for p in self.players:
            u = db_handler.get_user(str(p.id))
            cur_bal = u["balance"] if u else 0
            winnings = split_pot if p in winners else 0
            refund = self.stacks[p.id] + winnings
            db_handler.update_balance(str(p.id), cur_bal + refund)

        w_names = ", ".join([w.mention for w in winners])
        win_title = HAND_NAMES[best_rank[0]]

        embed = self.build_embed(last_action_text=action_desc, finished=True)
        embed.add_field(name="🃏 ADU KARTU (SHOWDOWN)", value=summary_text, inline=False)
        embed.add_field(
            name="🎉 HASIL AKHIR",
            value=f"Pemenang: {w_names}\nKombinasi Terbaik: **{win_title}**\nHadiah: **+{split_pot} murjilis** / pemenang!",
            inline=False
        )
        await interaction.response.edit_message(embed=embed, view=self)


    # --- BUTTON HANDLERS --- #

    @discord.ui.button(label="👁️ CEK KARTU", style=discord.ButtonStyle.secondary, row=0)
    async def check_cards_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        user = interaction.user
        if user.id not in self.hole_cards:
            return await interaction.response.send_message("Lu bukan pemain di meja ini kocak!", ephemeral=True)

        cards = self.hole_cards[user.id]
        c_str = " ".join([format_card(c) for c in cards])
        await interaction.response.send_message(f"🤫 **Kartu Rahasia Lu:** {c_str}", ephemeral=True)

    @discord.ui.button(label="🟢 CHECK", style=discord.ButtonStyle.secondary, row=1)
    async def check_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_action(interaction, "CHECK")

    @discord.ui.button(label="📞 CALL", style=discord.ButtonStyle.primary, row=1)
    async def call_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_action(interaction, "CALL")

    @discord.ui.button(label="🚀 RAISE", style=discord.ButtonStyle.success, row=1)
    async def raise_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        user = interaction.user
        curr_p = self.get_current_player()

        if user.id != curr_p.id:
            return await interaction.response.send_message("Sabar kocak, belum giliran lu!", ephemeral=True)

        user_id = user.id
        curr_bet = self.round_bets[user_id]
        stack = self.stacks[user_id]
        min_raise = max(self.highest_bet + 1, 10)
        max_raise = curr_bet + stack

        if stack <= 0 or min_raise > max_raise:
            return await interaction.response.send_message("Chip lu udah abis/ALL-IN, gak bisa Raise lagi!", ephemeral=True)

        modal = RaiseModal(self, min_raise, max_raise)
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="🏳️ FOLD", style=discord.ButtonStyle.danger, row=1)
    async def fold_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_action(interaction, "FOLD")


# ==================== COG CLASS ==================== #

class CardGames(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(aliases=["texasholdem"])
    async def poker(self, ctx, amount: str = None):
        """Poker"""
        user_id = str(ctx.author.id)

        is_blocked, remaining, loan_amt = db_handler.check_and_apply_bet_cooldown(user_id)
        if is_blocked:
            return await ctx.send(f"⚠️ **PINJOL NUNGGAK!** Utang **{loan_amt} murjilis** lu belum dibayar!\nCooldown: **{remaining} detik**.")

        if not amount:
            return await ctx.send("Mau pasang buy-in berapa di Poker? Pake `aa poker <jumlah>` atau `aa poker all`!")

        user = db_handler.get_user(user_id)
        current_bal = user["balance"] if user else 0

        if current_bal <= 0:
            return await ctx.send("Saldo lu 0 kocak! Klaim `aa daily` dulu.")

        bet = current_bal if amount.lower() == "all" else int(amount) if amount.isdigit() else 0
        if bet <= 0 or bet > current_bal:
            return await ctx.send(f"Saldo gak cukup! Saldo lu cuma **{current_bal} murjilis**.")

        db_handler.update_balance(user_id, current_bal - bet)

        lobby = PokerLobbyView(ctx.author, bet, self)
        embed = lobby.build_embed()
        lobby.message = await ctx.send(embed=embed, view=lobby)

    async def start_poker_game(self, interaction: discord.Interaction, players, bet):
        deck = get_deck()
        game_view = PokerGameView(players, bet, deck)
        embed = game_view.build_embed(last_action_text="Game dimulai! Siap-siap pasang taruhan.")
        await interaction.response.edit_message(embed=embed, view=game_view)

    @commands.command(aliases=["blackjack"])
    async def bj(self, ctx, amount: str = None):
        """BlackJack"""
        user_id = str(ctx.author.id)

        is_blocked, remaining, loan_amt = db_handler.check_and_apply_bet_cooldown(user_id)
        if is_blocked:
            return await ctx.send(f"⚠️ **PINJOL NUNGGAK!** Utang **{loan_amt} murjilis** lu belum dibayar!\nCooldown: **{remaining} detik**.")

        if not amount:
            return await ctx.send("Mau taruhan berapa di BJ? Pake `aa bj <jumlah>` atau `aa bj all`!")

        user = db_handler.get_user(user_id)
        current_bal = user["balance"] if user else 0

        if current_bal <= 0:
            return await ctx.send("Saldo lu 0 kocak! Klaim `aa daily` dulu.")

        bet = current_bal if amount.lower() == "all" else int(amount) if amount.isdigit() else 0
        if bet <= 0 or bet > current_bal:
            return await ctx.send(f"Saldo gak cukup! Saldo lu cuma **{current_bal} murjilis**.")

        db_handler.update_balance(user_id, current_bal - bet)

        lobby = BJLobbyView(ctx.author, bet, self)
        embed = lobby.build_lobby_embed()
        await ctx.send(embed=embed, view=lobby)

    async def start_multiplayer_bj_game(self, interaction: discord.Interaction, players, bet):
        deck = get_deck()
        game_view = BJMultiGameView(players, bet, deck)
        embed = game_view.build_game_embed()
        await interaction.response.edit_message(embed=embed, view=game_view)

    @commands.command(aliases=["highlow_cmd", "hl"])
    async def highlow(self, ctx, amount: str = None):
        """High-Low"""
        user_id = str(ctx.author.id)

        is_blocked, remaining, loan_amt = db_handler.check_and_apply_bet_cooldown(user_id)
        if is_blocked:
            return await ctx.send(f"⚠️ **PINJOL NUNGGAK!** Utang **{loan_amt} murjilis** lu belum dibayar!\nCooldown: **{remaining} detik**.")

        if not amount:
            return await ctx.send("Mau taruhan berapa di High-Low? Pake `aa hl <jumlah>` atau `aa hl all`!")

        user = db_handler.get_user(user_id)
        current_bal = user["balance"] if user else 0

        if current_bal <= 0:
            return await ctx.send("Saldo lu 0 kocak! Klaim `aa daily` dulu.")

        bet = current_bal if amount.lower() == "all" else int(amount) if amount.isdigit() else 0
        if bet <= 0 or bet > current_bal:
            return await ctx.send(f"Saldo gak cukup! Saldo lu cuma **{current_bal} murjilis**.")

        db_handler.update_balance(user_id, current_bal - bet)

        view = HighLowView(ctx.author.id, bet)
        embed = view.build_embed(status="Tebak apakah kartu berikutnya lebih tinggi atau lebih rendah!")
        await ctx.send(embed=embed, view=view)

    @commands.command(aliases=["baccarat"])
    async def bac(self, ctx, amount: str = None):
        """Baccarat"""
        user_id = str(ctx.author.id)

        is_blocked, remaining, loan_amt = db_handler.check_and_apply_bet_cooldown(user_id)
        if is_blocked:
            return await ctx.send(f"⚠️ **PINJOL NUNGGAK!** Utang **{loan_amt} murjilis** lu belum dibayar!\nCooldown: **{remaining} detik**.")

        if not amount:
            return await ctx.send("Mau taruhan berapa di Baccarat? Pake `aa bac <jumlah>` atau `aa bac all`!")

        user = db_handler.get_user(user_id)
        current_bal = user["balance"] if user else 0

        if current_bal <= 0:
            return await ctx.send("Saldo lu 0 kocak! Klaim `aa daily` dulu.")

        bet = current_bal if amount.lower() == "all" else int(amount) if amount.isdigit() else 0
        if bet <= 0 or bet > current_bal:
            return await ctx.send(f"Saldo gak cukup! Saldo lu cuma **{current_bal} murjilis**.")

        db_handler.update_balance(user_id, current_bal - bet)

        view = BaccaratChoiceView(ctx.author.id, bet)
        embed = discord.Embed(
            title="🏛️ MEJA BACCARAT CASINO",
            description=f"Taruhan: **{bet} murjilis**\n\nPilih posisi taruhan lu pake tombol di bawah:\n🔵 **PLAYER** (Payout 2x)\n🔴 **BANKER** (Payout 1.95x)\n🟢 **TIE / SERI** (Payout 9x)",
            color=discord.Color.gold()
        )
        await ctx.send(embed=embed, view=view)

async def setup(bot):
    await bot.add_cog(CardGames(bot))
