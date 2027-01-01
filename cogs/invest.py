import discord
from discord.ext import commands, tasks
import time
import aiohttp
from database import db_handler

TICKERS = ["NVDA", "GOOG", "AAPL", "MSFT", "AMZN"]

class Invest(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.update_stocks_task.start() # Jalanin background task 15 menitan

    def cog_unload(self):
        self.update_stocks_task.cancel()

    # Background Task: Nyedot harga dari Yahoo Finance tiap 15 menit
    @tasks.loop(minutes=15)
    async def update_stocks_task(self):
        await self.fetch_real_stock_prices()

    @update_stocks_task.before_loop
    async def before_update_stocks(self):
        await self.bot.wait_until_ready()

    async def fetch_real_stock_prices(self):
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        async with aiohttp.ClientSession(headers=headers) as session:
            for ticker in TICKERS:
                url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}"
                try:
                    async with session.get(url) as resp:
                        if resp.status == 200:
                            data = await resp.json()
                            meta = data["chart"]["result"][0]["meta"]
                            current_price = int(meta.get("regularMarketPrice", 100))
                            prev_close = int(meta.get("chartPreviousClose", current_price))
                            db_handler.update_stock_price_in_db(ticker, current_price, prev_close)
                except Exception as e:
                    print(f"Error fetching {ticker}: {e}")

    @commands.command(hidden=True)
    @commands.is_owner()
    async def force(self, ctx):
        """Force Fetch"""
        msg = await ctx.send("📡 *Memperbarui data bursa saham Wall Street secara manual...*")
        await self.fetch_real_stock_prices()
        await msg.edit(content="⚡ **PASAR SAHAM UPDATED!** Harga resmi diperbarui dari Yahoo Finance. Cek pake `aa invest`!")

    @commands.command(aliases=["saham"])
    async def invest(self, ctx):
        """Melihat pasar saham"""
        companies = db_handler.get_companies()

        embed = discord.Embed(
            title="🇺🇸 BURSA EFEK WALL STREET (UPDATE TIAP 15 MENIT)",
            description="Harga terhubung langsung dengan Yahoo Finance ($ USD ➔ Murjilis)!\nBeli saham pake: `aa buy <KODE> <jumlah_lembar>`",
            color=discord.Color.green()
        )

        for c in companies:
            diff = c["price"] - c["last_price"]
            if diff > 0:
                trend = f"📈 (+${diff} / +{round((diff/c['last_price'])*100, 2)}%)"
            elif diff < 0:
                trend = f"📉 (${diff} / {round((diff/c['last_price'])*100, 2)}%)"
            else:
                trend = "➖ (Stagnan / Tutup)"

            text = f"Kode: **{c['code']}** | Harga: **{c['price']} murjilis** / lembar\nTrend Perubahan: {trend}\n───────────────"
            embed.add_field(name=c["name"], value=text, inline=False)

        await ctx.send(embed=embed)

    @commands.command()
    async def buy(self, ctx, code: str = None, shares: int = None):
        """Beli saham"""
        if not code or not shares or shares <= 0:
            await ctx.send("Format salah kocak! Pake: `aa buy <KODE> <jumlah_lembar>`")
            return

        user_id = str(ctx.author.id)
        success, msg = db_handler.buy_shares(user_id, code.upper(), shares)
        await ctx.send(msg)

    @commands.command()
    async def sell(self, ctx, code: str = None, shares: int = None):
        """Jual saham"""
        if not code or not shares or shares <= 0:
            await ctx.send("Format salah kocak! Pake: `aa sell <KODE> <jumlah_lembar>`")
            return

        user_id = str(ctx.author.id)
        success, msg = db_handler.sell_shares(user_id, code.upper(), shares)
        await ctx.send(msg)

    @commands.command(aliases=["portfolio"])
    async def port(self, ctx):
        """Melihat portofolio"""
        user_id = str(ctx.author.id)
        rows = db_handler.get_portfolio(user_id)

        if not rows:
            await ctx.send("Lu belum punya saham di Wall Street! Beli gih pake `aa invest` terus `aa buy`.")
            return

        embed = discord.Embed(
            title=f"💼 PORTOFOLIO SAHAM WALL STREET {ctx.author.display_name}",
            color=discord.Color.gold()
        )

        total_asset = 0
        for r in rows:
            val = r["shares"] * r["price"]
            total_asset += val
            embed.add_field(
                name=f"{r['name']} ({r['company_code']})",
                value=f"Milik Lu: **{r['shares']} lembar**\nHarga Pasar: **{r['price']} murjilis**\nEstimasi Nilai: **{val} murjilis**",
                inline=False
            )

        embed.set_footer(text=f"Total Aset Saham Lu: {total_asset} murjilis")
        await ctx.send(embed=embed)

async def setup(bot):
    await bot.add_cog(Invest(bot))
