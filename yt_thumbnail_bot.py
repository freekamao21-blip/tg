"""YouTube link bhejo -> title + HD thumbnail milega.

Install: pip install python-telegram-bot httpx yt-dlp
Run:     code me BOT_TOKEN daalo, phir  python yt_thumbnail_bot.py
"""
import asyncio
import logging
import re

import httpx
import yt_dlp
from telegram import ReplyKeyboardMarkup, Update
from telegram.ext import (Application, CommandHandler, ContextTypes,
                          MessageHandler, filters)

BOT_TOKEN = "8851493999:AAG5KTNUWNoWM7pyGV1ulNKnURODn0YdTJU"  # BotFather wala token

logging.basicConfig(level=logging.INFO)
# httpx ke logs me bot token dikh jata hai, isliye band
logging.getLogger("httpx").setLevel(logging.WARNING)

YT_REGEX = re.compile(
    r"(?:youtu\.be/|youtube\.com/(?:watch\?(?:\S*?&)?v=|shorts/|live/|embed/))"
    r"([A-Za-z0-9_-]{11})"
)


async def get_title(client, video_id):
    r = await client.get(
        "https://www.youtube.com/oembed",
        params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"},
    )
    return r.json()["title"] if r.status_code == 200 else None


async def get_thumbnail(client, video_id):
    # Sabse best quality pehle try hogi
    for name in ("maxresdefault", "sddefault", "hqdefault"):
        r = await client.get(f"https://i.ytimg.com/vi/{video_id}/{name}.jpg")
        if r.status_code == 200:
            return r.content
    return None


CHANNEL_REGEX = re.compile(
    r"youtube\.com/(@[^/?\s]+|(?:channel|c|user)/[^/?\s]+)|^(@[^/?\s]+)$"
)


BUTTON = "📺 Last 6 Videos"
KEYBOARD = ReplyKeyboardMarkup([[BUTTON]], resize_keyboard=True)


def fetch_latest(channel_url):
    opts = {"extract_flat": True, "playlistend": 6, "quiet": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"{channel_url}/videos", download=False)
    return list(info.get("entries") or [])


async def latest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["waiting_channel"] = True
    await update.message.reply_text(
        "Channel ka link bhejo, jaise https://youtube.com/@channelname"
    )


async def send_latest(update: Update, text):
    channel = CHANNEL_REGEX.search(text)
    if not channel:
        await update.message.reply_text("Ye channel link nahi hai. Button dobara dabao.")
        return

    url = f"https://www.youtube.com/{channel.group(1) or channel.group(2)}"
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            await update.message.reply_text("Ruko, last 6 videos nikal raha hoon...")
            videos = await asyncio.to_thread(fetch_latest, url)
            if not videos:
                await update.message.reply_text("Koi video nahi mila.")
                return

            for number, item in enumerate(videos, 1):
                caption = f"{number}. {item['title']}\nhttps://youtu.be/{item['id']}"
                image = await get_thumbnail(client, item["id"])
                if image:
                    await update.message.reply_photo(photo=image, caption=caption)
                else:
                    await update.message.reply_text(caption)
    except Exception:
        logging.exception("Error")
        await update.message.reply_text("Videos nahi nikal paye. Link check karo.")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "YouTube link bhejo, main title aur HD thumbnail dunga.\n"
        "Channel ke last 6 videos ke liye neeche button dabao.",
        reply_markup=KEYBOARD,
    )


async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if text == BUTTON:
        await latest(update, context)
        return
    # button ke baad wala message, ya seedha channel link
    waiting = context.user_data.pop("waiting_channel", False)
    if not YT_REGEX.search(text) and (waiting or CHANNEL_REGEX.search(text)):
        await send_latest(update, text)
        return

    match = YT_REGEX.search(update.message.text)
    if not match:
        await update.message.reply_text("Sahi YouTube link bhejo.")
        return

    video_id = match.group(1)
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            title = await get_title(client, video_id)
            image = await get_thumbnail(client, video_id)

        if not image:
            await update.message.reply_text("Thumbnail nahi mila. Link check karo.")
            return

        title = title or "Title nahi mila"
        await update.message.reply_photo(photo=image, caption=title)
        # File ke roop me bhi, taaki Telegram quality kam na kare
        await update.message.reply_document(document=image, filename=f"{video_id}.jpg")
    except Exception:
        logging.exception("Error")
        await update.message.reply_text("Kuch gadbad ho gayi, thodi der baad try karo.")


def main():
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("latest", latest))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link))
    app.run_polling()


if __name__ == "__main__":
    main()
