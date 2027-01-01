import discord
from discord.ext import commands
import random
import time
import asyncio
from database import db_handler

# ==================== COG CLASS ==================== #

class Economy(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(aliases=["status", "ping"])
    async def info(self, ctx):
        """Cek status"""
        ping = round(self.bot.latency * 1000)

        # Hitung Uptime
        start = getattr(self.bot, 'start_time', time.time())
        uptime_sec = int(time.time() - start)
        jam = uptime_sec // 3600
        menit = (uptime_sec % 3600) // 60
        detik = uptime_sec % 60

        # Cek Koneksi DB
        try:
            conn = db_handler.get_connection()
            conn.close()
            db_status = "🟢 Connected (MariaDB)"
        except Exception:
            db_status = "🔴 Disconnected / Error"

        embed = discord.Embed(
            title="⚡ STATUS BOT MURJILIS",
            color=discord.Color.green()
        )
        embed.add_field(name="🟢 Status System", value="**ONLINE & SIAP RUNGKAD**", inline=False)
        embed.add_field(name="📶 Latency / Ping", value=f"`{ping} ms`", inline=True)
        embed.add_field(name="⏱️ Uptime", value=f"`{jam}j {menit}m {detik}s`", inline=True)
        embed.add_field(name="🗄️ Database", value=f"`{db_status}`", inline=False)
        embed.set_footer(text="Running on Linux • Python discord.py")

        await ctx.send(embed=embed)

    @commands.command()
    async def daily(self, ctx):
        """Klaim harian"""
        user_id = str(ctx.author.id)
        now = int(time.time())
        cooldown = 86400  # 24 jam
        reward = 100

        user = db_handler.get_user(user_id)

        if not user:
            db_handler.create_user(user_id, reward, now)
            await ctx.send(f"🎁 **Sedekah harian pertama!** Lu dapet **{reward} murjilis**. Total saldo: **{reward} murjilis**.")
        else:
            last_daily = user["last_daily"]
            if now - last_daily < cooldown:
                sisa = cooldown - (now - last_daily)
                jam = sisa // 3600
                menit = (sisa % 3600) // 60
                await ctx.send(f"Sabar napa, jatah harian lu masih cooldown. Coba lagi **{jam} jam {menit} menit** lagi.")
            else:
                new_bal = user["balance"] + reward
                db_handler.update_daily(user_id, new_bal, now)
                await ctx.send(f"🎁 **Sedekah harian masuk!** Lu dapet **{reward} murjilis**. Total saldo: **{new_bal} murjilis**.")

    @commands.command()
    async def bal(self, ctx):
        """Cek saldo"""
        user_id = str(ctx.author.id)
        user = db_handler.get_user(user_id)
        balance = user["balance"] if user else 0
        loan = user["loan_amount"] if user else 0
        msg = f"💳 Saldo lu saat ini: **{balance} murjilis**."
        if loan > 0:
            msg += f"\n⚠️ **Utang Pinjol:** {loan} murjilis (Bayar pake `aa bayar`)"
        await ctx.send(msg)

    @commands.command()
    async def top(self, ctx):
        """Top 5 server"""
        rows = db_handler.get_top_users(limit=100)
        if not rows:
            await ctx.send("Belum ada data sultan di server ini.")
            return

        msg = "🏆 **LIST USER SERVER** 🏆\n"
        for i, row in enumerate(rows, start=1):
            try:
                user_obj = await self.bot.fetch_user(int(row["user_id"]))
                name = user_obj.display_name
            except Exception:
                name = f"User({row['user_id']})"
            msg += f"{i}. **{name}** — {row['balance']} murjilis\n"

        await ctx.send(msg)

    @commands.command(aliases=["transfer", "pay"])
    async def tf(self, ctx, member: discord.Member = None, amount: int = None):
        """Transfer"""
        if not member or amount is None:
            await ctx.send("Format salah! Pake: `aa tf @user <jumlah>`")
            return

        if member == ctx.author or member.bot or amount <= 0:
            await ctx.send("Transfer yang bener dong kocak.")
            return

        sender_id = str(ctx.author.id)
        target_id = str(member.id)

        sender_user = db_handler.get_user(sender_id)
        sender_bal = sender_user["balance"] if sender_user else 0

        if sender_bal < amount:
            await ctx.send(f"Duit lu gak cukup! Saldo cuma **{sender_bal} murjilis**.")
            return

        target_user = db_handler.get_user(target_id)
        target_bal = target_user["balance"] if target_user else 0

        db_handler.update_balance(sender_id, sender_bal - amount)
        if not target_user:
            db_handler.create_user(target_id, amount, int(time.time()))
        else:
            db_handler.update_balance(target_id, target_bal + amount)

        await ctx.send(f"💸 **TRANSFER BERHASIL!** Lu udah ngirim **{amount} murjilis** ke {member.mention}.")

    @commands.command()
    async def pinjam(self, ctx, amount: int = None):
        """Pinjam duit"""
        if not amount or amount <= 0:
            await ctx.send("Mau pinjem berapa kocak? Format: `aa pinjam <jumlah>` (Maksimal 1000000 murjilis)")
            return

        user_id = str(ctx.author.id)
        user = db_handler.get_user(user_id)
        if not user:
            db_handler.create_user(user_id, 100, int(time.time()))
            user = db_handler.get_user(user_id)

        current_loan = user["loan_amount"]
        new_total_loan = current_loan + amount

        if new_total_loan > 1000000:
            await ctx.send(f"❌ **LIMIT PINJOL TERLAMPAUI!**\nMaksimal utang lu cuma **1000000 murjilis**. Lu udah punya utang **{current_loan} murjilis**!")
            return

        now = int(time.time())
        loan_time = user["loan_time"] if current_loan > 0 else now

        db_handler.update_balance(user_id, user["balance"] + amount)
        db_handler.update_loan(user_id, new_total_loan, loan_time)

        await ctx.send(
            f"🏦 **PINJOL CAIR!** Lu dapet pinjaman **+{amount} murjilis**.\n"
            f"Total Utang Lu: **{new_total_loan}/1000000 murjilis**.\n"
            f"⏰ **Tenggat Waktu:** 24 jam (1 hari). Kalau nunggak, lu kena denda **cooldown 1 jam** tiap kali mau judi!"
        )

    @commands.command()
    async def bayar(self, ctx, amount: str = None):
        """Bayar utang"""
        user_id = str(ctx.author.id)
        user = db_handler.get_user(user_id)

        if not user or user["loan_amount"] <= 0:
            await ctx.send("Lu gak punya utang pinjol kocak, ngapain bayar?")
            return

        loan = user["loan_amount"]
        cur_bal = user["balance"]

        if not amount:
            await ctx.send(f"Utang lu sekarang: **{loan} murjilis**. Mau bayar berapa? Pake `aa bayar <jumlah>` atau `aa bayar all`!")
            return

        if amount.lower() == "all":
            pay_amt = min(loan, cur_bal)
        else:
            try:
                pay_amt = int(amount)
            except ValueError:
                await ctx.send("Masukin nominal pembayaran yang bener.")
                return

        if pay_amt <= 0 or pay_amt > cur_bal:
            await ctx.send(f"Duit lu gak cukup! Saldo lu cuma **{cur_bal} murjilis**.")
            return

        if pay_amt > loan:
            pay_amt = loan

        new_loan = loan - pay_amt
        new_bal = cur_bal - pay_amt
        new_loan_time = 0 if new_loan == 0 else user["loan_time"]

        db_handler.update_balance(user_id, new_bal)
        db_handler.update_loan(user_id, new_loan, new_loan_time)

        if new_loan == 0:
            await ctx.send(f"🎉 **LUNAS!** Lu udah bayar **{pay_amt} murjilis**. Utang pinjol lu bersih!")
        else:
            await ctx.send(f"✅ **CICILAN BERHASIL!** Lu bayar **{pay_amt} murjilis**. Sisa utang: **{new_loan} murjilis**.")

    @commands.command(name="help")
    async def custom_help(self, ctx):
        """Help Menu"""
        
        def fmt(cmd_name, usage=""):
            cmd = self.bot.get_command(cmd_name)
            desc = cmd.help if (cmd and cmd.help) else "Tidak ada deskripsi."
            arg_str = f" {usage}" if usage else ""
            return f"`aa {cmd_name}{arg_str}` — {desc}"

        embed = discord.Embed(
            title="PANDUAN BANTUAN BOT MURJILIS",
            description="Gunakan prefix `aa` di awal perintah.\nContoh: `aa bal`\n",
            color=discord.Color.gold()
        )

        embed.add_field(
            name="💵 EKONOMI",
            value="\n".join([
                fmt("daily"),
                fmt("bal"),
                fmt("tf", "<@user> <jumlah>"),
                fmt("top")
            ]),
            inline=False
        )

        embed.add_field(
            name="💵 PINJOL",
            value="\n".join([
                fmt("pinjam", "<jumlah>"),
                fmt("bayar", "<jumlah|all>")
            ]),
            inline=False
        )

        embed.add_field(
            name="PEKERJAAN",
            value="\n".join([
                fmt("lamar", "<pekerjaan>"),
                fmt("kerja"),
                fmt("pindah", "<pekerjaan>"),
                fmt("resign")
            ])
        )

        embed.add_field(
            name="📈 BURSA SAHAM",
            value="\n".join([
                fmt("invest"),
                fmt("buy", "<KODE> <lembar>"),
                fmt("sell", "<KODE> <lembar>"),
                fmt("port")
            ]),
            inline=False
        )

        embed.add_field(
            name="🃏 KASINO",
            value="\n".join([
                fmt("slot", "<taruhan>"),
                fmt("bj", "<taruhan>"),
                fmt("hl", "<taruhan>"),
                fmt("bac", "<taruhan>"),
                fmt("poker", "<buyin>")
            ]),
            inline=False
        )

        embed.add_field(
            name="🕹️ MINIGAME",
            value="\n".join([
                fmt("mines", "<taruhan>"),
                fmt("cf", "<taruhan>"),
                fmt("snail", "<taruhan>")
            ]),
            inline=False
        )

        embed.add_field(
            name="⚽ BOLA",
            value="\n".join([
                fmt("judbol"),
                fmt("pasang", "<ID> <pilihan> <taruhan>")
            ]),
            inline=False
        )
        await ctx.send(embed=embed)

    @commands.command(hidden=True)
    @commands.is_owner()
    async def murjilanshownupwithsamdinthenherirunning(self, ctx, amount: int, member: discord.Member = None):
        target = member or ctx.author
        user_id = str(target.id)
        user = db_handler.get_user(user_id)
        current_bal = user["balance"] if user else 0
        new_bal = current_bal + amount

        if not user:
            db_handler.create_user(user_id, new_bal, int(time.time()))
        else:
            db_handler.update_balance(user_id, new_bal)

        await ctx.send(f"⚡ **MANTRA AKTIF!** Berhasil nambah **+{amount} murjilis** ke {target.mention}.")

async def setup(bot):
    await bot.add_cog(Economy(bot))
