import discord
import random
from database import db_handler

# ==================== MINES UI COMPONENTS ==================== #

CF_WR = 30

class MinesTileButton(discord.ui.Button):
    def __init__(self, index, row):
        super().__init__(style=discord.ButtonStyle.secondary, label="❓", row=row)
        self.index = index

    async def callback(self, interaction: discord.Interaction):
        view: MinesView = self.view
        if interaction.user.id != view.user_id:
            await interaction.response.send_message("Eits! Ini lapak mines orang lain, bikin game sendiri pake `aa mines`!", ephemeral=True)
            return

        if not view.active:
            return

        await view.handle_tile_click(interaction, self.index)

class CashoutButton(discord.ui.Button):
    def __init__(self):
        super().__init__(style=discord.ButtonStyle.success, label="💰 CASH OUT (Buka 1 Tile Dulu)", row=3, disabled=True)

    async def callback(self, interaction: discord.Interaction):
        view: MinesView = self.view
        if interaction.user.id != view.user_id:
            await interaction.response.send_message("Ini bukan game lu kocak!", ephemeral=True)
            return

        if not view.active or len(view.revealed) == 0:
            return

        await view.handle_cashout(interaction)

class MinesView(discord.ui.View):
    multipliers = {1: 1.4, 2: 2.5, 3: 3.6, 4: 4.7, 5: 5.8, 6: 10.0}

    def __init__(self, user_id: int, bet: int):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.bet = bet
        self.bombs = random.sample(range(9), 3)
        self.revealed = set()
        self.active = True

        self.tiles = []
        for i in range(9):
            row = i // 3
            btn = MinesTileButton(i, row)
            self.tiles.append(btn)
            self.add_item(btn)

        self.cashout_btn = CashoutButton()
        self.add_item(self.cashout_btn)

    async def on_timeout(self):
        if self.active:
            self.active = False
            for child in self.children:
                child.disabled = True
            if len(self.revealed) > 0:
                count = len(self.revealed)
                mult = self.multipliers[count]
                payout = int(self.bet * mult)
                u = db_handler.get_user(str(self.user_id))
                cur = u["balance"] if u else 0
                db_handler.update_balance(str(self.user_id), cur + payout)

    async def handle_tile_click(self, interaction: discord.Interaction, index: int):
        if index in self.bombs:
            self.active = False
            for i, btn in enumerate(self.tiles):
                btn.disabled = True
                if i in self.bombs:
                    btn.label = "💣"
                    btn.style = discord.ButtonStyle.danger
                elif i in self.revealed:
                    btn.label = "💎"
                    btn.style = discord.ButtonStyle.success
                else:
                    btn.label = "⬛"
                    btn.style = discord.ButtonStyle.secondary

            self.cashout_btn.disabled = True
            self.cashout_btn.label = "💥 RUNGKAD!"

            embed = discord.Embed(
                title="💣 DHARMMM! KENA BOM!",
                description=f"Lu malah injek bom di slot ke-{index+1}!\nTaruhan **{self.bet} murjilis** lu melayang ke langit.",
                color=discord.Color.red()
            )
            await interaction.response.edit_message(embed=embed, view=self)
        else:
            self.revealed.add(index)
            self.tiles[index].label = "💎"
            self.tiles[index].style = discord.ButtonStyle.success
            self.tiles[index].disabled = True

            count = len(self.revealed)
            mult = self.multipliers[count]
            potential_payout = int(self.bet * mult)

            if count == 6:
                self.active = False
                for btn in self.tiles:
                    btn.disabled = True
                    if btn.index in self.bombs:
                        btn.label = "💣"
                self.cashout_btn.disabled = True
                self.cashout_btn.label = "🏆 MAX WIN (10x)"

                u = db_handler.get_user(str(self.user_id))
                cur = u["balance"] if u else 0
                db_handler.update_balance(str(self.user_id), cur + potential_payout)

                embed = discord.Embed(
                    title="🏆 SULTAN BONTANG! MAX WIN!",
                    description=f"Lu berhasil nemuin semua **6 Diamond 💎** tanpa kena bom!\n\nMultiplier: **10x**\nTotal Menang: **+{potential_payout} murjilis** 🎉",
                    color=discord.Color.gold()
                )
                await interaction.response.edit_message(embed=embed, view=self)
            else:
                self.cashout_btn.disabled = False
                self.cashout_btn.label = f"💰 CASH OUT ({potential_payout} murjilis | {mult}x)"

                embed = discord.Embed(
                    title="💎 MINES 3x3 (3 Bom)",
                    description=f"Lolos **{count}x**! Multiplier sekarang: **{mult}x**\nPotential Win: **{potential_payout} murjilis**\n\nMau lanjut klik tile lagi atau **CASH OUT**?",
                    color=discord.Color.green()
                )
                await interaction.response.edit_message(embed=embed, view=self)

    async def handle_cashout(self, interaction: discord.Interaction):
        self.active = False
        count = len(self.revealed)
        mult = self.multipliers[count]
        payout = int(self.bet * mult)

        for btn in self.tiles:
            btn.disabled = True
            if btn.index in self.bombs:
                btn.label = "💣"
        self.cashout_btn.disabled = True
        self.cashout_btn.label = "✅ CASHED OUT"

        u = db_handler.get_user(str(self.user_id))
        cur = u["balance"] if u else 0
        db_handler.update_balance(str(self.user_id), cur + payout)

        embed = discord.Embed(
            title="💰 CASH OUT BERHASIL!",
            description=f"Lu ngamanin **{count}x** diamond 💎!\nMultiplier: **{mult}x**\nTotal Diterima: **+{payout} murjilis**",
            color=discord.Color.blue()
        )
        await interaction.response.edit_message(embed=embed, view=self)
