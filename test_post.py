"""
Test script: generate and send ONE test post immediately.
Usage: python test_post.py
"""
import asyncio
import logging
from telegram import Bot
from telegram.constants import ParseMode
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHANNEL_ID

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s]: %(message)s")
logger = logging.getLogger(__name__)


async def test():
    logger.info("=== TEST MODE: Generating one post ===")

    from news_collector import collect_all_news
    from copywriter import generate_post
    from media_finder import get_media_for_post
    import io

    # Collect
    logger.info("Collecting news...")
    articles = collect_all_news()
    logger.info(f"Found {len(articles)} articles")
    for i, a in enumerate(articles, 1):
        logger.info(f"  {i}. [{a.get('source', '?')}] {a['title'][:80]}")

    if not articles:
        logger.error("No articles found! Check your API keys.")
        return

    # Generate post
    logger.info("\nGenerating post with Claude AI...")
    post = generate_post(articles)
    logger.info(f"\n{'='*50}\nGENERATED POST:\n{'='*50}")
    print(post["text"])
    print(f"{'='*50}")
    logger.info(f"Keywords: {post.get('keywords', [])}")

    # Get media
    logger.info("\nFetching media...")
    media = get_media_for_post(post.get("keywords", []))
    logger.info(f"Media type: {media['type']}, size: {len(media['data']) // 1024 if media['data'] else 0}KB")

    # Ask to send
    send = input("\nSend this post to your channel? (yes/no): ").strip().lower()
    if send not in ("yes", "y", "да"):
        logger.info("Cancelled.")
        return

    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    me = await bot.get_me()
    logger.info(f"Bot: @{me.username}")

    text = post["text"]
    if media["type"] == "photo" and media["data"]:
        photo_io = io.BytesIO(media["data"])
        photo_io.name = "photo.jpg"
        await bot.send_photo(
            chat_id=TELEGRAM_CHANNEL_ID,
            photo=photo_io,
            caption=text,
            parse_mode=ParseMode.HTML,
        )
        logger.info("✅ Photo post sent!")
    else:
        await bot.send_message(
            chat_id=TELEGRAM_CHANNEL_ID,
            text=text,
            parse_mode=ParseMode.HTML,
        )
        logger.info("✅ Text post sent!")


if __name__ == "__main__":
    asyncio.run(test())
