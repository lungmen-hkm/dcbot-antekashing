import discord
from database import db_handler
from .helpers import HAND_NAMES, evaluate_best_hand, format_card, get_deck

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
