import discord
from discord.ext import commands, tasks
import aiohttp
import os
import time
from database import db_handler

ODDS_API_KEY = os.getenv("ODDS_API_KEY", "")
# Pilihan liga: soccer_epl (Premier League), soccer_uefa_champs_league, dll
SPORT_KEY = "soccer_epl"

class Bola(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(hidden=True)
    @commands.is_owner()
    async def fetchmatches(self, ctx):
        """Owner: Narik jadwal bola real-life + Odds terbaru dari API"""
        if not ODDS_API_KEY:
            await ctx.send("❌ API Key belum dipasang di `.env` kocak! Setel `ODDS_API_KEY` dulu.")
            return

        url = f"https://api.the-odds-api.com/v4/sports/{SPORT_KEY}/odds/?apiKey={ODDS_API_KEY}&regions=eu&markets=h2h"

        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                if resp.status != 200:
                    await ctx.send(f"❌ Gagal narik API (Status: {resp.status}). Cek API Key lu!")
                    return
                data = await resp.json()

        if not data:
            await ctx.send("⚽ Lagi gak ada jadwal pertandingan bola terdekat di API.")
            return

        conn = db_handler.get_connection()
        cursor = conn.cursor(dictionary=True)

        added_count = 0
        for match in data[:5]: # Ambil 5 match terdekat
            team_a = match["home_team"]
            team_b = match["away_team"]
            
            # Ambil odds dari bookmaker pertama (misal Unibet / 888sport)
            odds_a, odds_b, odds_draw = 2.0, 2.0, 3.0 # Default
            if match.get("bookmakers"):
                outcomes = match["bookmakers"][0]["markets"][0]["outcomes"]
                for o in outcomes:
                    if o["name"] == team_a:
                        odds_a = float(o["price"])
                    elif o["name"] == team_b:
                        odds_b = float(o["price"])
                    elif o["name"] == "Draw":
                        odds_draw = float(o["price"])

            # Cek apakah match udah ada di DB
            cursor.execute("SELECT id FROM matches WHERE team_a = %s AND team_b = %s AND status = 'OPEN'", (team_a, team_b))
            if not cursor.fetchone():
                cursor.execute(
                    "INSERT INTO matches (team_a, team_b, odds_a, odds_b, odds_draw) VALUES (%s, %s, %s, %s, %s)",
                    (team_a, team_b, odds_a, odds_b, odds_draw)
                )
                added_count += 1

        conn.commit()
        cursor.close()
        conn.close()

        await ctx.send(f"✅ **BERHASIL FETCH API!** Dapet **{added_count} pertandingan baru** dari Liga Inggris real-life!")

    @commands.command(aliases=["matches", "jadwal"])
    async def judbol(self, ctx):
        """List match"""
        conn = db_handler.get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM matches WHERE status = 'OPEN'")
        rows = cursor.fetchall()
        cursor.close()
        conn.close()

        if not rows:
            await ctx.send("⚽ Belum ada pasaran bola aktif. Minta Admin ngetik `aa fetchmatches` dulu!")
            return

        embed = discord.Embed(
            title="⚽ PASARAN JUDBOL REAL-LIFE (The Odds API)",
            description="Pilih ID match & pasang murjilis lu: `aa pasang <ID> <1/2/draw> <jumlah>`",
            color=discord.Color.blue()
        )

        for match in rows:
            text = (
                f"🔴 **[1] {match['team_a']}** (Odds: {match['odds_a']}x)\n"
                f"🔵 **[2] {match['team_b']}** (Odds: {match['odds_b']}x)\n"
                f"⚪ **[draw] Seri** (Odds: {match['odds_draw']}x)\n"
                f"───────────────"
            )
            embed.add_field(name=f"Match ID: #{match['id']} | {match['team_a']} vs {match['team_b']}", value=text, inline=False)

        await ctx.send(embed=embed)

    @commands.command()
    async def pasang(self, ctx, match_id: int = None, choice: str = None, amount: str = None):
        """Pasang taruhan"""
        if not match_id or not choice or not amount:
            await ctx.send("Format salah kocak! Pake: `aa pasang <ID_Match> <1/2/draw> <jumlah>`\nContoh: `aa pasang 1 1 500`")
            return

        choice = choice.lower()
        if choice not in ["1", "2", "draw"]:
            await ctx.send("Pilihan cuma ada `1` (Tim Kandang), `2` (Tim Tandang), atau `draw` (Seri)!")
            return

        user_id = str(ctx.author.id)
        user = db_handler.get_user(user_id)
        current_bal = user["balance"] if user else 0

        if amount.lower() == "all":
            bet = current_bal
        else:
            try:
                bet = int(amount)
            except ValueError:
                await ctx.send("Masukin angka taruhan yang bener.")
                return

        if bet <= 0 or bet > current_bal:
            await ctx.send(f"Saldo lu gak cukup! Dompet lu cuma ada **{current_bal} murjilis**.")
            return

        conn = db_handler.get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM matches WHERE id = %s AND status = 'OPEN'", (match_id,))
        match = cursor.fetchone()

        if not match:
            cursor.close()
            conn.close()
            await ctx.send("ID Match itu gak ditemukan atau udah ditutup!")
            return

        # Potong Saldo & Simpan Taruhan
        db_handler.update_balance(user_id, current_bal - bet)
        cursor.execute(
            "INSERT INTO bets (match_id, user_id, choice, amount) VALUES (%s, %s, %s, %s)",
            (match_id, user_id, choice, bet)
        )
        conn.commit()
        cursor.close()
        conn.close()

        target_name = match['team_a'] if choice == '1' else (match['team_b'] if choice == '2' else 'SERI')
        await ctx.send(f"✅ **TARUHAN BERHASIL DITERIMA!**\nLu pasang **{bet} murjilis** untuk **{target_name}** pada match *{match['team_a']} vs {match['team_b']}*.")

    @commands.command(hidden=True)
    @commands.is_owner()
    async def settle(self, ctx, match_id: int, winner: str):
        """Owner: Selesaikan match & otomatis cairkan murjilis ke pemenang (1 / 2 / draw)"""
        winner = winner.lower()
        if winner not in ["1", "2", "draw"]:
            await ctx.send("Status pemenang harus `1`, `2`, atau `draw`!")
            return

        conn = db_handler.get_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT * FROM matches WHERE id = %s AND status = 'OPEN'", (match_id,))
        match = cursor.fetchone()

        if not match:
            cursor.close()
            conn.close()
            await ctx.send("Match gak ada atau udah pernah di-settle!")
            return

        multiplier = match['odds_a'] if winner == '1' else (match['odds_b'] if winner == '2' else match['odds_draw'])
        winner_name = match['team_a'] if winner == '1' else (match['team_b'] if winner == '2' else 'SERI')

        cursor.execute("UPDATE matches SET status = 'FINISHED', winner = %s WHERE id = %s", (winner, match_id))
        cursor.execute("SELECT * FROM bets WHERE match_id = %s", (match_id,))
        all_bets = cursor.fetchall()

        winners_count = 0
        for bet in all_bets:
            if bet['choice'] == winner:
                payout = int(bet['amount'] * multiplier)
                u = db_handler.get_user(bet['user_id'])
                cur_bal = u['balance'] if u else 0
                db_handler.update_balance(bet['user_id'], cur_bal + payout)
                winners_count += 1

        conn.commit()
        cursor.close()
        conn.close()

        await ctx.send(
            f"🏁 **MATCH #{match_id} RESMI SELESAI!**\n"
            f"Hasil Akhir Real-Life: **{winner_name}**!\n"
            f"🎉 Total **{winners_count} penjudbol** berhasil cair murjilis-nya!"
        )

async def setup(bot):
    await bot.add_cog(Bola(bot))
