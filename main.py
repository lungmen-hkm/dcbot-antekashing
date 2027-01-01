import discord
from discord.ext import commands
import os
import asyncio
import time
import config

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix=["aa ", "aa"], intents=intents, help_command=None)
bot.start_time = time.time()

@bot.event
async def on_ready():
    print(f"Bot udah gass sebagai: {bot.user.name}")

async def main():
    async with bot:
        await bot.load_extension("cogs.economy")
        await bot.load_extension("cogs.bola")
        await bot.load_extension("cogs.invest")
        await bot.load_extension("cogs.gamble")
        await bot.load_extension("cogs.cardgames")
        await bot.load_extension("cogs.job")
        await bot.start(config.TOKEN)

if __name__ == "__main__":
    asyncio.run(main())
