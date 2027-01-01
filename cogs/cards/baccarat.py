import discord
from database import db_handler
from .helpers import format_card, get_deck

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
