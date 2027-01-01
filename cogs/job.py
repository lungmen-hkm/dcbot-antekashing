import discord
from discord.ext import commands
import time
import random
from database import db_handler

JOBS = {
    "tambang": {"name": "Pekerja Tambang ⛏️", "salary": 450},
    "dokter": {"name": "Dokter Malpraktik 🩺", "salary": 400},
    "bandar": {"name": "Asisten Bandar 🎲", "salary": 350},
    "pedagang": {"name": "Pedagang Asongan 🧺", "salary": 250},
    "supir": {"name": "Supir Angkot 🚐", "salary": 150}
}

class Job(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def _get_or_create_user(self, user_id: str):
        """Helper biar gak perlu nulis ulang boilerplate get/create user di setiap command."""
        user = db_handler.get_user(user_id)
        if not user:
            db_handler.create_user(user_id, 100, 0)
            user = db_handler.get_user(user_id)
        return user

    @commands.command()
    async def lamar(self, ctx, job_input: str = None):
        """Lamar pekerjaan (aa lamar <pekerjaan/random>)"""
        if not job_input:
            job_list = "\n".join([f"• `{k}` — {v['name']} (Gaji: {v['salary']}/jam)" for k, v in JOBS.items()])
            await ctx.send(
                f"📋 **DAFTAR LOKER KERJAAN:**\n{job_list}\n\n"
                f"*Format: `aa lamar <pekerjaan>` (Chance 10%) atau `aa lamar random` (Chance 100%)*"
            )
            return

        user_id = str(ctx.author.id)
        user = self._get_or_create_user(user_id)

        current_job = user.get("job")
        if current_job:
            job_name = JOBS.get(current_job, {}).get("name", current_job)
            await ctx.send(f"⚠️ Lu kan udah kerja jadi **{job_name}**! Resign dulu (`aa resign`) atau ganti pake `aa ganti <pekerjaan>`.")
            return

        target_job = job_input.lower()

        if target_job == "random":
            chosen = random.choice(list(JOBS.keys()))
            db_handler.set_user_job(user_id, chosen)
            await ctx.send(f"🎉 **SELAMAT!** Lu diterima kerja jalur instan/pasrah jadi **{JOBS[chosen]['name']}** dengan gaji **{JOBS[chosen]['salary']} murjilis/jam**!")
            return

        if target_job not in JOBS:
            await ctx.send("Kagak ada pekerjaan itu di bursa loker kocak! Cek `aa lamar` buat liat daftarnya.")
            return

        now = int(time.time())
        last_rejected = user.get("last_rejected") or 0
        cooldown = 1800  # 30 menit

        if now - last_rejected < cooldown:
            remaining = cooldown - (now - last_rejected)
            mins = remaining // 60
            secs = remaining % 60
            await ctx.send(
                f"🚫 **HRD MASIH ENEK LIAT CV LU!**\n"
                f"Tunggu **{mins} menit {secs} detik** lagi kalau mau coba nasib ngelamar kerjaan spesifik, "
                f"atau buang gengsi lu terus pake `aa lamar random` aja!"
            )
            return

        if random.random() <= 0.10:
            db_handler.set_user_job(user_id, target_job)
            await ctx.send(f"🔥 **HOKI PARAH!** Lu lolos seleksi ketat (10% chance) & resmi jadi **{JOBS[target_job]['name']}**! Gaji: **{JOBS[target_job]['salary']} murjilis/jam**.")
        else:
            db_handler.set_rejected_cooldown(user_id, now)
            await ctx.send(f"❌ **REJECTED!** CV lu dibuang ke tong sampah sama HRD {JOBS[target_job]['name']}! Kena *blacklist* 30 menit. Lu melipir dulu atau pake `aa lamar random`!")

    @commands.command()
    async def kerja(self, ctx):
        """Ambil gaji pekerjaan per jam"""
        user_id = str(ctx.author.id)
        user = db_handler.get_user(user_id)

        if not user or not user.get("job"):
            await ctx.send("Lu pengangguran kocak! Lamar kerjaan dulu pake `aa lamar` baru bisa dapet gaji.")
            return

        job_key = user.get("job")
        if job_key not in JOBS:
            await ctx.send("Pekerjaan lu gak valid, coba resign dulu pake `aa resign`!")
            return

        now = int(time.time())
        last_work = user.get("last_work") or 0
        cooldown = 3600

        if now - last_work < cooldown:
            remaining = cooldown - (now - last_work)
            mins = remaining // 60
            secs = remaining % 60
            await ctx.send(f"⏳ Lu baru aja kerja! Istirahat dulu **{mins} menit {secs} detik** lagi biar gak tipes.")
            return

        job_info = JOBS[job_key]
        salary = job_info["salary"]
        current_balance = user.get("balance", 0)
        new_bal = current_balance + salary

        db_handler.update_work(user_id, new_bal, now)

        await ctx.send(f"🛠️ {ctx.author.mention} selesai shift sebagai **{job_info['name']}** dan digaji **+{salary} murjilis**! Saldo sekarang: **{new_bal} murjilis**.")

    @commands.command(aliases=["pindah"])
    async def ganti(self, ctx, job_input: str = None):
        """Ganti pekerjaan instan (Biaya: 10.000 murjilis)"""
        if not job_input or job_input.lower() not in JOBS:
            await ctx.send("Kerjaan gak valid kocak! Cek `aa lamar` buat liat daftarnya.")
            return

        user_id = str(ctx.author.id)
        user = self._get_or_create_user(user_id)

        if not user.get("job"):
            await ctx.send("Lu kan belum punya kerjaan kocak! Lamar gratis pake `aa lamar <pekerjaan>`, gak usah buang-buang 10.000 murjilis.")
            return

        balance = user.get("balance", 0)
        if balance < 10000:
            await ctx.send("Kagak mampu! Butuh **10.000 murjilis** buat bayar orang dalam biar bisa ganti kerjaan.")
            return

        target = job_input.lower()
        if user.get("job") == target:
            await ctx.send("Lu kan udah kerja di situ kocak!")
            return

        db_handler.update_balance(user_id, balance - 10000)
        db_handler.set_user_job(user_id, target)
        await ctx.send(f"💸 **10.000 murjilis melayang!** {ctx.author.mention} resmi pindah kerjaan via jalur ordal jadi **{JOBS[target]['name']}**!")

    @commands.command()
    async def resign(self, ctx):
        """Keluar dari pekerjaan saat ini"""
        user_id = str(ctx.author.id)
        user = db_handler.get_user(user_id)

        if not user or not user.get("job"):
            await ctx.send("Lu emang lagi pengangguran, mau resign dari mana?")
            return

        job_key = user.get("job")
        old_job = JOBS[job_key]["name"] if job_key in JOBS else "Pekerjaan Lama"
        db_handler.set_user_job(user_id, None)
        await ctx.send(f"🏃 Lu resmi resign dari **{old_job}** dan sekarang balik jadi pengangguran lagi.")

async def setup(bot):
    await bot.add_cog(Job(bot))
