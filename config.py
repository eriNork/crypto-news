import os
from dotenv import load_dotenv

load_dotenv()

# Telegram
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID")

# AI
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

# News APIs
CRYPTOPANIC_API_KEY = os.getenv("CRYPTOPANIC_API_KEY")
NEWS_API_KEY = os.getenv("NEWS_API_KEY")

# Media APIs
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY")
UNSPLASH_ACCESS_KEY = os.getenv("UNSPLASH_ACCESS_KEY")

# Scheduler
MIN_INTERVAL_HOURS = int(os.getenv("MIN_INTERVAL_HOURS", "4"))
MAX_INTERVAL_HOURS = int(os.getenv("MAX_INTERVAL_HOURS", "7"))

# Language
POST_LANGUAGE = os.getenv("POST_LANGUAGE", "ru")

# Crypto keywords for filtering
CRYPTO_KEYWORDS = [
    "bitcoin", "btc", "ethereum", "eth", "crypto", "cryptocurrency",
    "blockchain", "defi", "nft", "altcoin", "stablecoin", "binance",
    "coinbase", "sec", "cftc", "regulation", "cbdc", "web3",
    "solana", "ripple", "xrp", "dogecoin", "trump", "fed", "federal reserve",
    "interest rate", "inflation", "sanctions", "crypto ban", "crypto law",
    "крипто", "биткоин", "эфириум", "блокчейн", "регулирование"
]

# RSS Feeds for crypto news
RSS_FEEDS = [
    "https://cointelegraph.com/rss",
    "https://coindesk.com/arc/outboundfeeds/rss/",
    "https://decrypt.co/feed",
    "https://cryptonews.com/news/feed/",
    "https://bitcoinmagazine.com/.rss/full/",
    "https://www.newsbtc.com/feed/",
    "https://ambcrypto.com/feed/",
]

# CryptoPanic categories
CRYPTOPANIC_CATEGORIES = ["news", "media"]
CRYPTOPANIC_FILTER = "hot"  # hot, rising, bullish, bearish, important, saved, lol

# Media search keywords mapping
MEDIA_KEYWORDS_MAP = {
    "bitcoin": ["bitcoin cryptocurrency", "bitcoin gold", "digital currency"],
    "ethereum": ["ethereum blockchain", "crypto technology"],
    "regulation": ["government regulation", "law finance", "capitol building"],
    "trump": ["donald trump", "white house", "politics finance"],
    "federal reserve": ["federal reserve bank", "interest rates", "finance"],
    "defi": ["decentralized finance", "blockchain technology"],
    "nft": ["digital art nft", "blockchain art"],
    "crypto": ["cryptocurrency market", "digital finance", "crypto trading"],
    "default": ["cryptocurrency", "bitcoin", "blockchain technology", "digital finance"]
}
