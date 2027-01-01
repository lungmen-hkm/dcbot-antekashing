import discord
from database import db_handler
from .helpers import card_value_hl, format_card, get_deck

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
