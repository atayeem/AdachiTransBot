import os

import aiohttp
import discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN = os.environ["DISCORD_TOKEN"]
GOOGLE_API_KEY = os.environ["GOOGLE_TRANSLATE_API_KEY"]

GOOGLE_TRANSLATE_URL = (
    "https://translation.googleapis.com/language/translate/v2"
)

# guild ID -> source channel ID -> (destination channel ID, target language)

SERVER_CHANNELS = {
    # Server 1: English <-> Russian
    1583655801682272348: {
        1583655803569578147: (1583655933316432002, "ru"),
        1583655933316432002: (1583655803569578147, "en"),
    },

    # Server 2: English <-> Japanese
    1424435980517117985: {
        1424435982119338009: (1502827816218132655, "ja"),
        1502827816218132655: (1424435982119338009, "en"),
    },
}

class TranslationBot(commands.Bot):
    async def setup_hook(self):
        self.session = aiohttp.ClientSession()

    async def close(self):
        await self.session.close()
        await super().close()


intents = discord.Intents.default()
intents.message_content = True

bot = TranslationBot(
    command_prefix="!",
    intents=intents,
)


async def translate(text: str, target: str) -> str:
    params = {
        "key": GOOGLE_API_KEY,
    }

    payload = {
        "q": text,
        "target": target,
        "format": "text",
    }

    async with bot.session.post(
        GOOGLE_TRANSLATE_URL,
        params=params,
        json=payload,
    ) as response:
        response.raise_for_status()
        data = await response.json()

    return data["data"]["translations"][0]["translatedText"]


async def send_translation(channel, username, text):
    prefix = f"**{discord.utils.escape_markdown(username)}:** "

    first = True

    while text:
        limit = 2000 - (len(prefix) if first else 0)

        if len(text) > limit:
            split_at = text.rfind(" ", 0, limit)
            if split_at <= 0:
                split_at = limit
        else:
            split_at = len(text)

        chunk = text[:split_at]
        text = text[split_at:].lstrip()

        await channel.send(
            (prefix if first else "") + chunk,
            allowed_mentions=discord.AllowedMentions.none(),
        )

        first = False


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")


@bot.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return

    # Find this server's translation configuration
    server = SERVER_CHANNELS.get(message.guild.id)

    if server is None:
        return

    # Find this channel's translation destination
    route = server.get(message.channel.id)

    if route is None:
        return

    destination_id, target_language = route

    destination = message.guild.get_channel(destination_id)

    if destination is None:
        return

    if not message.content.strip():
        return

    try:
        translated = await translate(
            message.content,
            target_language,
        )

        await send_translation(
            destination,
            message.author.display_name,
            translated,
        )

    except aiohttp.ClientResponseError as e:
        print(f"Google API error: {e.status} {e.message}")

    except Exception as e:
        print(f"Translation error: {e}")


bot.run(DISCORD_TOKEN)
