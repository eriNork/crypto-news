import asyncio
import logging
import random
import io
from datetime import datetime, timedelta

from telegram import Bot, InputFile
from telegram.constants import ParseMode
from telegram.error import TelegramError
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from config import (
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHANNEL_ID,
    MIN_INTERVAL_HOURS, MAX_INTERVAL_HOURS,
    ANTHROPIC_API_KEY
)
from news_collector import collect_all_news
from copywriter import generate_post
from media_finder import get_media_for_post, save_media_temp, cleanup_temp_file

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ]
)
logger = logging.getLogger(__name__)

# Track posted articles to avoid duplicates
posted_titles: set[str] = set()


def validate_config():
    """Check all required env vars are set."""
    errors = []
    if not TELEGRAM_BOT_TOKEN:
        errors.append("TELEGRAM_BOT_TOKEN not set")
    if not TELEGRAM_CHANNEL_ID:
        errors.append("TELEGRAM_CHANNEL_ID not set")
    if not ANTHROPIC_API_KEY:
        errors.append("ANTHROPIC_API_KEY not set (AI copywriting disabled)")
        # Non-fatal, fallback will work

    if errors:
        for err in errors:
            logger.warning(f"Config warning: {err}")

    fatal = [e for e in errors if "TOKEN" in e or "CHANNEL" in e]
    if fatal:
        raise ValueError(f"Fatal config errors: {', '.join(fatal)}")


async def send_post(bot: Bot, post_data: dict, media: dict):
    """Send post to Telegram channel with or without media."""
    text = post_data.get("text", "")
    if not text:
        logger.warning("Empty post text, skipping")
        return False

    keywords = post_data.get("keywords", [])
    media_type = media.get("type", "none")
    media_data = media.get("data")

    temp_path = None
    try:
        if media_type == "photo" and media_data:
            photo_io = io.BytesIO(media_data)
            photo_io.name = "photo.jpg"
            await bot.send_photo(
                chat_id=TELEGRAM_CHANNEL_ID,
                photo=photo_io,
                caption=text,
                parse_mode=ParseMode.HTML,
            )
            logger.info("Sent photo post")

        elif media_type == "video" and media_data:
            temp_path = save_media_temp(media_data, "video")
            if temp_path:
                with open(temp_path, "rb") as vf:
                    await bot.send_video(
                        chat_id=TELEGRAM_CHANNEL_ID,
                        video=InputFile(vf, filename="video.mp4"),
                        caption=text,
                        parse_mode=ParseMode.HTML,
                        supports_streaming=True,
                    )
                logger.info("Sent video post")
            else:
                # Fallback to text
                await bot.send_message(
                    chat_id=TELEGRAM_CHANNEL_ID,
                    text=text,
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=False,
                )
        else:
            # Text only
            await bot.send_message(
                chat_id=TELEGRAM_CHANNEL_ID,
                text=text,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=False,
            )
            logger.info("Sent text post")

        return True

    except TelegramError as e:
        logger.error(f"Telegram error sending post: {e}")
        # Try text-only fallback
        if media_type != "none":
            try:
                await bot.send_message(
                    chat_id=TELEGRAM_CHANNEL_ID,
                    text=text,
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=False,
                )
                logger.info("Sent text fallback post")
                return True
            except TelegramError as e2:
                logger.error(f"Fallback also failed: {e2}")
        return False

    finally:
        if temp_path:
            cleanup_temp_file(temp_path)


async def run_posting_cycle(bot: Bot):
    """Main cycle: collect news → generate post → find media → publish."""
    logger.info("=" * 50)
    logger.info(f"Starting posting cycle at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    try:
        # 1. Collect news
        articles = collect_all_news()
        if not articles:
            logger.warning("No articles collected, skipping cycle")
            return

        # Filter already-posted articles
        new_articles = [
            a for a in articles
            if a.get("title", "")[:50] not in posted_titles
        ]

        if not new_articles:
            logger.warning("All top articles already posted, skipping")
            return

        logger.info(f"Found {len(new_articles)} new articles to process")

        # 2. Generate AI post
        post_data = generate_post(new_articles)
        if not post_data.get("text"):
            logger.error("Failed to generate post text")
            return

        # 3. Get media
        keywords = post_data.get("keywords", [])
        prefer_video = random.random() < 0.25  # 25% chance for video
        media = get_media_for_post(keywords, prefer_video=prefer_video)

        # 4. Send to Telegram
        success = await send_post(bot, post_data, media)

        if success:
            # Mark articles as posted
            for a in new_articles[:3]:
                posted_titles.add(a.get("title", "")[:50])
            # Keep set size manageable
            if len(posted_titles) > 200:
                oldest = list(posted_titles)[:50]
                for t in oldest:
                    posted_titles.discard(t)

            logger.info(f"Post sent successfully! Articles used: {post_data.get('articles_used', [])}")
        else:
            logger.error("Failed to send post")

    except Exception as e:
        logger.error(f"Error in posting cycle: {e}", exc_info=True)


def get_next_interval_seconds() -> int:
    """Return random interval between MIN and MAX hours in seconds."""
    hours = random.uniform(MIN_INTERVAL_HOURS, MAX_INTERVAL_HOURS)
    seconds = int(hours * 3600)
    logger.info(f"Next post scheduled in {hours:.1f} hours ({seconds}s)")
    return seconds


async def dynamic_scheduler(bot: Bot):
    """Run posting cycles with random intervals between MIN_HOURS and MAX_HOURS."""
    logger.info(f"Dynamic scheduler started. Interval: {MIN_INTERVAL_HOURS}-{MAX_INTERVAL_HOURS} hours")

    # Run first post after a short delay (30 seconds for startup)
    await asyncio.sleep(30)

    while True:
        await run_posting_cycle(bot)
        interval = get_next_interval_seconds()
        next_time = datetime.now() + timedelta(seconds=interval)
        logger.info(f"Next post at: {next_time.strftime('%Y-%m-%d %H:%M:%S')}")
        await asyncio.sleep(interval)


async def main():
    """Entry point."""
    logger.info("🚀 CryptoNews Bot starting...")

    # Validate configuration
    try:
        validate_config()
    except ValueError as e:
        logger.critical(f"Configuration error: {e}")
        logger.critical("Please set up your .env file. Copy .env.example to .env and fill in your keys.")
        return

    # Initialize bot
    bot = Bot(token=TELEGRAM_BOT_TOKEN)

    try:
        # Test connection
        me = await bot.get_me()
        logger.info(f"Bot connected: @{me.username} ({me.first_name})")

        # Test channel access
        try:
            chat = await bot.get_chat(TELEGRAM_CHANNEL_ID)
            logger.info(f"Channel found: {chat.title or TELEGRAM_CHANNEL_ID}")
        except TelegramError as e:
            logger.error(f"Cannot access channel {TELEGRAM_CHANNEL_ID}: {e}")
            logger.error("Make sure the bot is added as admin to the channel!")
            return

        logger.info("✅ All checks passed. Starting news posting loop...")
        logger.info(f"Posting interval: {MIN_INTERVAL_HOURS}-{MAX_INTERVAL_HOURS} hours")

        # Run the dynamic posting loop
        await dynamic_scheduler(bot)

    except TelegramError as e:
        logger.critical(f"Bot token error: {e}")
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.critical(f"Unexpected error: {e}", exc_info=True)


if __name__ == "__main__":
    asyncio.run(main())
