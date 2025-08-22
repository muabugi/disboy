import discord

print("discord.py-self version:", discord.__version__)
print("Intents attribute:", hasattr(discord, "Intents"))

intents = discord.Intents.default()
print("Default intents created:", intents)
