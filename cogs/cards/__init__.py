import discord
from discord.ext import commands
from database import db_handler
from .helpers import get_deck

from .baccarat import BaccaratChoiceView
from .blackjack import BJLobbyView, BJMultiGameView
from .highlow import HighLowView
from .poker import PokerLobbyView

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
        lobby.message = await ctx.send(embed=embed, view=lobby)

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
