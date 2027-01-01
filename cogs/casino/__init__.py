import discord
from discord.ext import commands
import random
import asyncio
from database import db_handler

from .mines import MinesView

class Gamble(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(aliases=["slots"])
    async def slot(self, ctx, amount: str = None):
        """Judi Selot"""
        user_id = str(ctx.author.id)

        # Cek denda pinjol nunggak
        is_blocked, remaining, loan_amt = db_handler.check_and_apply_bet_cooldown(user_id)
        if is_blocked:
            await ctx.send(f"⚠️ **PINJOL NUNGGAK!** Utang **{loan_amt} murjilis** lu belum dibayar!\nLu kena denda **cooldown 1 jam**. Sisa: **{remaining} detik**.")
            return

        if not amount:
            await ctx.send("Mau taruhan berapa di slot? Pake `aa slot <jumlah>` atau `aa slot all`!")
            return

        user = db_handler.get_user(user_id)
        current_bal = user["balance"] if user else 0

        if current_bal <= 0:
            await ctx.send("Saldo lu 0 kocak! Klaim `aa daily` atau `aa pinjam` dulu!")
            return

        if amount.lower() == "all":
            bet = current_bal
        else:
            try:
                bet = int(amount)
            except ValueError:
                await ctx.send("Masukin angka taruhan yang bener.")
                return

        if bet <= 0 or bet > current_bal:
            await ctx.send(f"Saldo lu gak cukup! Cuma ada **{current_bal} murjilis**.")
            return

        # Potong modal awal
        db_handler.update_balance(user_id, current_bal - bet)

        symbols = ["🍋", "🍒", "🍇", "🔔", "💎", "7️⃣"]

        # Animasi Spin Reel
        msg = await ctx.send("🎰 **MESIN SLOT SPINTIME** 🎰\n│ ❓ │ ❓ │ ❓ │\n*Reel 1 lagi muter...*")
        await asyncio.sleep(1)

        r1 = random.choice(symbols)
        await msg.edit(content=f"🎰 **MESIN SLOT SPINTIME** 🎰\n│ {r1} │ ❓ │ ❓ │\n*Reel 2 lagi muter...*")
        await asyncio.sleep(1)

        r2 = random.choice(symbols)
        await msg.edit(content=f"🎰 **MESIN SLOT SPINTIME** 🎰\n│ {r1} │ {r2} │ ❓ │\n*Reel terakhir lagi muter...*")
        await asyncio.sleep(1)

        r3 = random.choice(symbols)

        # Hitung Payout
        payout = 0
        if r1 == r2 == r3:
            if r1 == "7️⃣":
                mult = 15
            elif r1 == "💎":
                mult = 10
            else:
                mult = 5
            payout = int(bet * mult)
            res_text = f"🎉 **JACKPOT SULTAN!** dapet KEMBAR 3 ({r1})!\nMultiplier: **{mult}x** | Dapet **+{payout} murjilis**!"
        elif r1 == r2 or r2 == r3 or r1 == r3:
            mult = 2
            payout = int(bet * mult)
            res_text = f"✨ **LUMAYAN KEMBAR 2!**\nMultiplier: **2x** | Dapet **+{payout} murjilis**!"
        else:
            res_text = f"💥 **RUNGKAD TOTAL!** Gak ada simbol yang cocok.\nModal **{bet} murjilis** lu melayang!"

        if payout > 0:
            u = db_handler.get_user(user_id)
            db_handler.update_balance(user_id, u["balance"] + payout)

        await msg.edit(content=f"🎰 **MESIN SLOT SPINTIME** 🎰\n│ {r1} │ {r2} │ {r3} │\n\n{res_text}")

    @commands.command(aliases=["snailrace", "garden"])
    async def snail(self, ctx, choice: int = None, amount: str = None):
        """Balap Siput"""
        user_id = str(ctx.author.id)

        # Cek denda pinjol
        is_blocked, remaining, loan_amt = db_handler.check_and_apply_bet_cooldown(user_id)
        if is_blocked:
            await ctx.send(f"⚠️ **PINJOL NUNGGAK!** Utang **{loan_amt} murjilis** lu belum dibayar!\nCooldown: **{remaining} detik**.")
            return

        if not choice or choice not in [1, 2, 3, 4] or not amount:
            await ctx.send("Format salah kocak! Pake: `aa snail <nomor_siput_1-4> <jumlah>`\nContoh: `aa snail 2 100` (Jagoan Siput #2 sebesar 100 murjilis)")
            return

        user = db_handler.get_user(user_id)
        current_bal = user["balance"] if user else 0

        if current_bal <= 0:
            await ctx.send("Saldo lu 0 kocak! Klaim `aa daily` dulu.")
            return

        if amount.lower() == "all":
            bet = current_bal
        else:
            try:
                bet = int(amount)
            except ValueError:
                await ctx.send("Masukin angka taruhan yang bener.")
                return

        if bet <= 0 or bet > current_bal:
            await ctx.send(f"Saldo lu gak cukup! Cuma ada **{current_bal} murjilis**.")
            return

        # Potong modal
        db_handler.update_balance(user_id, current_bal - bet)

        track_length = 8
        positions = [0, 0, 0, 0] # Posisi 4 siput
        snails = ["🐌1", "🐌2", "🐌3", "🐌4"]

        def render_track():
            board = "🐌 **ARENA BALAP SIPUT SNAILGARDEN** 🏁\n"
            for i in range(4):
                p = positions[i]
                line = "░" * p + snails[i] + "░" * (track_length - p) + "🏁"
                board += f"{line}\n"
            return board

        msg = await ctx.send(render_track() + f"\n*Siput siap-siap meluncur... Lu jagoan Siput #{choice}!*")
        await asyncio.sleep(1.5)

        winner = None
        while not winner:
            await asyncio.sleep(1.2)
            # Setiap step, tiap siput maju 1-2 langkah acak
            for i in range(4):
                positions[i] += random.randint(1, 2)
                if positions[i] >= track_length:
                    positions[i] = track_length
                    if not winner:
                        winner = i + 1 # Siput ke-(i+1) menang!

            await msg.edit(content=render_track() + f"\n*Siput lagi merayap sekuat tenaga...*")

        # Hasil Balapan
        mult = 3.5
        payout = int(bet * mult)

        if choice == winner:
            u = db_handler.get_user(user_id)
            db_handler.update_balance(user_id, u["balance"] + payout)
            res = f"🎉 **JAGOAN LU MENANG!** Siput #{winner} mendarat pertama di finish!\nLu dapet **{mult}x** lipat! **+{payout} murjilis**!"
        else:
            res = f"💥 **RUNGKAD!** Yang menang malah Siput #{winner}.\nTaruhan **{bet} murjilis** lu melayang!"

        await msg.edit(content=render_track() + f"\n🏁 **BALAPAN SELESAI!**\n{res}")

    @commands.command()
    async def cf(self, ctx, amount: str = None):
        """Coinflip"""
        user_id = str(ctx.author.id)

        is_blocked, remaining, loan_amt = db_handler.check_and_apply_bet_cooldown(user_id)
        if is_blocked:
            await ctx.send(f"⚠️ **PINJOL NUNGGAK!** Utang **{loan_amt} murjilis** lu udah lewat 1 hari belum dibayar!\nLu kena denda **cooldown 1 jam** tiap kali mau judi. Sisa cooldown: **{remaining} detik**.")
            return

        if not amount:
            await ctx.send("Mau taruhan berapa kocak? Pake `aa cf <jumlah>` atau `aa cf all`!")
            return

        user = db_handler.get_user(user_id)
        current_bal = user["balance"] if user else 0

        if current_bal <= 0:
            await ctx.send("Kasian amat, saldo lu 0. Klaim dulu gih pake `aa daily` atau pinjem pake `aa pinjam`!")
            return

        if amount.lower() == "all":
            bet = current_bal
        else:
            try:
                bet = int(amount)
            except ValueError:
                await ctx.send("Masukin angka yang bener dong, malah ngetik tulisan gak jelas.")
                return

        if bet <= 0 or bet > current_bal:
            await ctx.send(f"Saldo gak cukup kocak! Dompet lu cuma ada **{current_bal} murjilis**.")
            return

        msg = await ctx.send("🪙 *Koin dilempar ke udara...* 🪙")
        await asyncio.sleep(1)
        await msg.edit(content="🌀 *Koin lagi muter-muter di udara...* 🌀")
        await asyncio.sleep(1)

        win = random.random() < 0.3
        if win:
            new_bal = current_bal + bet
            result_text = f"🪙 **HOKI PARAH!** Koin mendarat di **MENANG**. Lu dapet **+{bet} murjilis**! Total saldo: **{new_bal} murjilis**."
        else:
            new_bal = current_bal - bet
            result_text = f"🪙 **RUNGKAD!** Koin mendarat di **KALAH**. Melayang dah **-{bet} murjilis**. Saldo tersisa: **{new_bal} murjilis**."

        db_handler.update_balance(user_id, new_bal)
        await msg.edit(content=result_text)

    @commands.command()
    async def mines(self, ctx, amount: str = None):
        """Mines 3x3"""
        user_id = str(ctx.author.id)

        is_blocked, remaining, loan_amt = db_handler.check_and_apply_bet_cooldown(user_id)
        if is_blocked:
            await ctx.send(f"⚠️ **PINJOL NUNGGAK!** Utang **{loan_amt} murjilis** lu belum dibayar!\nCooldown: **{remaining} detik**.")
            return

        if not amount:
            await ctx.send("Mau taruhan berapa di Mines? Pake `aa mines <jumlah>` atau `aa mines all`!")
            return

        user = db_handler.get_user(user_id)
        current_bal = user["balance"] if user else 0

        if current_bal <= 0:
            await ctx.send("Kasian amat, saldo lu 0. Klaim dulu gih pake `aa daily` atau `aa pinjam`!")
            return

        if amount.lower() == "all":
            bet = current_bal
        else:
            try:
                bet = int(amount)
            except ValueError:
                await ctx.send("Masukin angka taruhan yang bener kocak.")
                return

        if bet <= 0 or bet > current_bal:
            await ctx.send(f"Saldo lu cuma ada **{current_bal} murjilis**, gak cukup buat taruhan **{bet}**!")
            return

        db_handler.update_balance(user_id, current_bal - bet)

        view = MinesView(ctx.author.id, bet)
        embed = discord.Embed(
            title="💣 MINES 3x3 (3 Bom)",
            description=f"Taruhan: **{bet} murjilis**\nAda 3 Bom tersembunyi! Klik salah satu tombol `❓` di bawah buat nyari Diamond 💎.",
            color=discord.Color.gold()
        )
        await ctx.send(embed=embed, view=view)

async def setup(bot):
    await bot.add_cog(Gamble(bot))
