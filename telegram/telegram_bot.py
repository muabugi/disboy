import json
import asyncio
from telethon import TelegramClient, events
from telethon.tl.types import MessageActionChatAddUser, MessageActionChatJoinedByLink

# Replace with your own Telegram API credentials
api_id = YOUR_API_ID  # int
api_hash = 'YOUR_API_HASH'  # str

client = TelegramClient('session_name', api_id, api_hash)

CONFIG_FILE = 'groups_config.json'

def load_config():
    with open(CONFIG_FILE, 'r') as f:
        return json.load(f)

def save_config(data):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(data, f, indent=4)

async def fetch_current_members(group_id):
    """Fetch current members of a group"""
    participants = await client.get_participants(group_id)
    return [p.id for p in participants]

async def check_for_new_users():
    """Compare known users vs current members and detect new ones"""
    config = load_config()
    updated = False
    for group in config['groups']:
        group_id = group['id']
        known_users = set(group.get('known_users', []))

        current_users = set(await fetch_current_members(group_id))

        new_users = current_users - known_users

        if new_users:
            print(f"New users detected in {group['name']}: {new_users}")

            for user_id in new_users:
                try:
                    user = await client.get_entity(user_id)
                    # Send welcome message
                    await client.send_message(user.id, group['welcome_message'])
                    print(f"Sent welcome message to {user.first_name}")
                except Exception as e:
                    print(f"Failed to send message to user {user_id}: {e}")

            # Update known users list
            group['known_users'] = list(current_users)
            updated = True

    if updated:
        save_config(config)

@client.on(events.NewMessage)
async def handler(event):
    # Handle explicit join events too (optional)
    if isinstance(event.action, (MessageActionChatAddUser, MessageActionChatJoinedByLink)):
        user_ids = event.action.users if hasattr(event.action, 'users') else [event.message.from_id]
        for user_id in user_ids:
            # Find group in config
            config = load_config()
            group = next((g for g in config['groups'] if g['id'] == event.chat_id), None)
            if group:
                user = await client.get_entity(user_id)
                print(f"{user.first_name} joined {group['name']}")

                # Send welcome message
                try:
                    await client.send_message(user.id, group['welcome_message'])
                except Exception as e:
                    print(f"Error sending message: {e}")

                # Update known users list
                if user_id not in group.get('known_users', []):
                    group['known_users'].append(user_id)
                    save_config(config)

async def periodic_check():
    while True:
        print("Checking for new users by comparing member lists...")
        await check_for_new_users()
        await asyncio.sleep(1200)  # 20 minutes

async def main():
    await client.start()
    print("Client started.")
    # Start periodic check task
    asyncio.create_task(periodic_check())
    await client.run_until_disconnected()

if __name__ == '__main__':
    asyncio.run(main())
