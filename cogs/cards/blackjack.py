import discord
from database import db_handler
from .helpers import calculate_bj_score, format_card, get_deck

# ==================== MULTIPLAYER BLACKJACK UI ==================== #

class BJLobbyView(discord.ui.View):
    def __init__(self, host: discord.User, bet: int, cog):
        super().__init__(timeout=30)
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
                    title="MEJA BLACKJACK DITUTUP",
                    description="Lobby dibatalkan karena timeout. Taruhan semua player udah dibalikin.",
                    color=discord.Color.red()
                )
                try:
                    await self.message.edit(embed=embed, view=self)
                except Exception:
                    pass

    @discord.ui.button(label="➕ JOIN", style=discord.ButtonStyle.success)
    async def join_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        user = interaction.user
        if user in self.players:
            return await interaction.response.send_message("Lu udah gabung di meja ini kocak!", ephemeral=True)

        if self.started:
            return await interaction.response.send_message("Game udah mulai kocak!", ephemeral=True)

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

        if self.started:
            return await interaction.response.send_message("Game udah mulai kocak!", ephemeral=True)

        self.started = True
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
