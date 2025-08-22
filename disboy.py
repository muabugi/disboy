import discord
import re
import asyncio
import json
import os
from collections import defaultdict
from rapidfuzz import process, fuzz  # for fuzzy matching
from dotenv import load_dotenv

load_dotenv() 

# Replace this with your actual **USER ACCOUNT TOKEN** (NOT a bot token)
TOKEN = os.getenv("TOKEN")

print(f"[DEBUG] TOKEN: {repr(TOKEN)}")

CHANNEL_IDS = [
    1408070414110031982,  # midjourney Id
    1105891500191129683,  # BASI AI prompt red team
    150074202727251969,   # roblox general channel id
    # Add more channel IDs as needed
]

MEMBER_CHECK_INTERVAL = 2 * 60  # 10 minutes in seconds
CACHE_FILE = "join_cache.json"
print("😎 i'm here puta ")

intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True
intents.members = True  # Important to get member info

client = discord.Client(intents=intents)

# Cache for processed messages and known members per guild
detected_message_cache = set()
known_members = defaultdict(set)

def save_cache():
    data = {
        "detected_messages": list(detected_message_cache),
        "known_members": {str(gid): list(members) for gid, members in known_members.items()}
    }
    with open(CACHE_FILE, "w") as f:
        json.dump(data, f)
    print("[Cache] Saved to disk.")

def load_cache():
    global detected_message_cache, known_members
    if not os.path.exists(CACHE_FILE):
        print("[Cache] No cache file found, starting fresh.")
        return
    with open(CACHE_FILE, "r") as f:
        data = json.load(f)
    detected_message_cache = set(data.get("detected_messages", []))
    known_members = defaultdict(set, {int(gid): set(members) for gid, members in data.get("known_members", {}).items()})
    print(f"[Cache] Loaded: {len(detected_message_cache)} messages, {len(known_members)} guilds.")

# Regex patterns to detect join messages mentioning new users
PATTERNS = [
    r"(welcome|joined|just arrived|say hi to|new member|hey everyone welcome) @?([^\s#@]+)",
    r"(please welcome|introduce yourself to) @?([^\s#@]+)",
    r"@?([^\s#@]+) (has joined|is here|just arrived)",
    r"everyone welcome @?([^\s#@]+)",
]

def find_join_username(message_content):
    for pattern in PATTERNS:
        match = re.search(pattern, message_content, re.IGNORECASE)
        if match:
            if len(match.groups()) >= 2:
                return match.group(2)
            else:
                return match.group(1)
    return None

def fuzzy_find_member(guild, username):
    members = guild.members
    candidates = []
    member_map = {}
    for m in members:
        names = [m.name, f"{m.name}#{m.discriminator}"]
        if m.nick:
            names.append(m.nick)
        for name in names:
            candidates.append(name)
            member_map[name] = m
    best_match = process.extractOne(username, candidates, scorer=fuzz.token_sort_ratio)
    if best_match and best_match[1] > 75:
        matched_name = best_match[0]
        return member_map[matched_name]
    return None

async def notify_user_of_join(guild, channel, username, message):
    user = client.get_user(client.user.id)
    msg_link = f"https://discord.com/channels/{guild.id}/{channel.id}/{message.id}"
    notify_msg = (
        f"Detected new user join in **{guild.name}** (channel: #{channel.name}):\n"
        f"User: {username}\n"
        f"Message link: {msg_link}\n\n"
        f"Sending a tailored welcome message..."
    )
    try:
        await user.send(notify_msg)
    except Exception as e:
        print(f"[Notify] Failed to send DM to self: {e}")

    member = None
    for m in guild.members:
        if m.name == username or (m.nick and m.nick == username):
            member = m
            break
    if not member:
        member = fuzzy_find_member(guild, username)

    if member:
        tailored_message = get_tailored_message_for_guild(guild, member)
        try:
            await member.send(tailored_message)
            await user.send(f"Successfully sent welcome message to {member.name}#{member.discriminator}")
        except Exception as e:
            await user.send(f"Failed to send welcome message to {member.name}: {e}")
    else:
        await user.send(f"Could not find member object for username '{username}' in {guild.name}")

def get_tailored_message_for_guild(guild, member):
    name = guild.name.lower()
    if "economics" in name:
        return (
            f"Hi {member.name}! 👋 Welcome to the Economics Club! "
            "Feel free to ask any questions or share your insights here. Looking forward to your contributions!"
        )
    elif "data science" in name:
        return (
            f"Hello {member.name}, welcome to Data Science Hub! 🚀 "
            "Check out the #resources channel to get started and don’t hesitate to connect with fellow members."
        )
    else:
        return (
            f"Welcome {member.name} to {guild.name}! 🎉 "
            "Glad to have you here. Reach out if you need any help."
        )

async def check_member_lists_periodically():
    await client.wait_until_ready()
    while not client.is_closed():
        print("[Periodic Check] Running member list cross-check...")
        for guild in client.guilds:
            try:
                members = await guild.fetch_members().flatten()
                print(f"[Periodic Check] Fetched {len(members)} members from '{guild.name}'.")
            except Exception as e:
                print(f"[Periodic Check] Failed to fetch members for {guild.name}: {e}")
                continue

            current_members = set(m.id for m in members)
            known = known_members[guild.id]

            new_members = current_members - known

            if new_members:
                print(f"[Periodic Check] New members detected in {guild.name}: {len(new_members)}")
                for member_id in new_members:
                    known.add(member_id)
                    member = guild.get_member(member_id)
                    if member:
                        user = client.get_user(client.user.id)
                        try:
                            print(f"[Periodic Check] Sending welcome message to {member.name}#{member.discriminator} in '{guild.name}'")
                            await member.send(get_tailored_message_for_guild(guild, member))
                            await user.send(f"Sent welcome message to {member.name}#{member.discriminator}")
                        except Exception as e:
                            print(f"[Periodic Check] Failed to send message to {member.name}: {e}")
                            await user.send(f"Failed to send message to {member.name}: {e}")
            else:
                print(f"[Periodic Check] No new members in {guild.name}.")

        save_cache()
        print(f"[Periodic Check] Sleeping for {MEMBER_CHECK_INTERVAL} seconds before next check.")
        await asyncio.sleep(MEMBER_CHECK_INTERVAL)

@client.event
async def on_ready():
    print(f"[Ready] Logged in as {client.user} ({client.user.id})")
    print(f"[Ready] Monitoring channels: {CHANNEL_IDS}")

    load_cache()

    # Initialize known members cache if empty
    for guild in client.guilds:
        if guild.id not in known_members or not known_members[guild.id]:
            known_members[guild.id] = set(m.id for m in guild.members)
            print(f"[Ready] Cached {len(known_members[guild.id])} members for guild '{guild.name}'")

    print("[Ready] Bot is ready and running.")

    client.loop.create_task(check_member_lists_periodically())

@client.event
async def on_message(message):
    if message.channel.id not in CHANNEL_IDS:
        return
    if message.author.id == client.user.id:
        return
    if message.id in detected_message_cache:
        return

    username = find_join_username(message.content)
    if username:
        print(f"[Message] Detected join message from '{message.author}' with username '{username}' in channel '{message.channel}'")
        detected_message_cache.add(message.id)
        try:
            await notify_user_of_join(message.guild, message.channel, username, message)
        except Exception as e:
            print(f"[Message] Error during notify_user_of_join: {e}")
        save_cache()

@client.event
async def on_message_edit(before, after):
    if after.channel.id not in CHANNEL_IDS:
        return
    if after.author.id == client.user.id:
        return

    if after.id in detected_message_cache:
        username = find_join_username(after.content)
        if not username:
            detected_message_cache.remove(after.id)
            user = client.get_user(client.user.id)
            await user.send(f"Join message edited to remove join info: {after.jump_url}")
            save_cache()
    else:
        username = find_join_username(after.content)
        if username:
            detected_message_cache.add(after.id)
            await notify_user_of_join(after.guild, after.channel, username, after)
            save_cache()

@client.event
async def on_message_delete(message):
    if message.channel.id not in CHANNEL_IDS:
        return
    if message.id in detected_message_cache:
        detected_message_cache.remove(message.id)
        user = client.get_user(client.user.id)
        await user.send(f"A detected join message was deleted: {message.jump_url}")
        save_cache()

client.run(TOKEN)
# client.run(TOKEN, bot=False)
