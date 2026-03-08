import feedparser
import requests
import logging
from datetime import datetime, timedelta, timezone
from bs4 import BeautifulSoup
import re
from config import (
    CRYPTOPANIC_API_KEY, NEWS_API_KEY,
    RSS_FEEDS, CRYPTO_KEYWORDS, CRYPTOPANIC_FILTER
)

logger = logging.getLogger(__name__)


def clean_html(text: str) -> str:
    """Remove HTML tags and clean text."""
    if not text:
        return ""
    soup = BeautifulSoup(text, "lxml")
    text = soup.get_text(separator=" ")
    text = re.sub(r'\s+', ' ', text).strip()
    return text[:1000]


def is_crypto_relevant(title: str, description: str = "") -> bool:
    """Check if news is relevant to crypto/politics topics."""
    combined = (title + " " + description).lower()
    return any(kw in combined for kw in CRYPTO_KEYWORDS)


def fetch_rss_news(hours_back: int = 8) -> list[dict]:
    """Collect news from RSS feeds."""
    articles = []
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours_back)

    for feed_url in RSS_FEEDS:
        try:
            feed = feedparser.parse(feed_url, agent="Mozilla/5.0")
            for entry in feed.entries[:10]:
                title = entry.get("title", "")
                description = clean_html(entry.get("summary", ""))
                link = entry.get("link", "")

                # Parse publish date
                pub_date = None
                if hasattr(entry, "published_parsed") and entry.published_parsed:
                    pub_date = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
                    pub_date = datetime(*entry.updated_parsed[:6], tzinfo=timezone.utc)

                if pub_date and pub_date < cutoff:
                    continue

                if not is_crypto_relevant(title, description):
                    continue

                articles.append({
                    "title": title,
                    "description": description,
                    "url": link,
                    "source": feed.feed.get("title", feed_url),
                    "published_at": pub_date.isoformat() if pub_date else "",
                    "keywords": extract_keywords(title + " " + description)
                })
        except Exception as e:
            logger.warning(f"RSS feed error {feed_url}: {e}")

    return articles


def fetch_cryptopanic_news() -> list[dict]:
    """Collect trending news from CryptoPanic API."""
    if not CRYPTOPANIC_API_KEY:
        return []

    articles = []
    try:
        url = "https://cryptopanic.com/api/free/v1/posts/"
        params = {
            "auth_token": CRYPTOPANIC_API_KEY,
            "filter": CRYPTOPANIC_FILTER,
            "public": "true",
            "kind": "news",
        }
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        for post in data.get("results", [])[:15]:
            title = post.get("title", "")
            currencies = [c.get("code", "") for c in post.get("currencies", [])]
            source = post.get("source", {}).get("title", "CryptoPanic")

            articles.append({
                "title": title,
                "description": f"Currencies: {', '.join(currencies)}" if currencies else "",
                "url": post.get("url", ""),
                "source": source,
                "published_at": post.get("published_at", ""),
                "votes": post.get("votes", {}),
                "keywords": currencies + extract_keywords(title)
            })
    except Exception as e:
        logger.warning(f"CryptoPanic API error: {e}")

    return articles


def fetch_newsapi_crypto() -> list[dict]:
    """Collect crypto + politics news from NewsAPI."""
    if not NEWS_API_KEY:
        return []

    articles = []
    queries = [
        "cryptocurrency regulation",
        "bitcoin politics",
        "crypto law SEC CFTC",
        "Trump bitcoin crypto",
        "crypto ban government",
        "CBDC digital currency government",
        "crypto market news",
    ]

    try:
        from_date = (datetime.now(timezone.utc) - timedelta(hours=10)).strftime("%Y-%m-%dT%H:%M:%S")
        url = "https://newsapi.org/v2/everything"

        for query in queries[:3]:  # Limit to avoid rate limits
            params = {
                "q": query,
                "from": from_date,
                "sortBy": "publishedAt",
                "language": "en",
                "apiKey": NEWS_API_KEY,
                "pageSize": 5,
            }
            resp = requests.get(url, params=params, timeout=10)
            if resp.status_code != 200:
                continue
            data = resp.json()

            for item in data.get("articles", []):
                title = item.get("title", "") or ""
                description = item.get("description", "") or ""
                if "[Removed]" in title:
                    continue
                articles.append({
                    "title": title,
                    "description": clean_html(description),
                    "url": item.get("url", ""),
                    "source": item.get("source", {}).get("name", "NewsAPI"),
                    "published_at": item.get("publishedAt", ""),
                    "keywords": extract_keywords(title + " " + description)
                })
    except Exception as e:
        logger.warning(f"NewsAPI error: {e}")

    return articles


def extract_keywords(text: str) -> list[str]:
    """Extract relevant keywords from text."""
    text_lower = text.lower()
    found = []
    keyword_map = {
        "bitcoin": "Bitcoin",
        "btc": "Bitcoin",
        "ethereum": "Ethereum",
        "eth": "Ethereum",
        "solana": "Solana",
        "xrp": "XRP",
        "ripple": "XRP",
        "dogecoin": "Dogecoin",
        "regulation": "regulation",
        "trump": "Trump",
        "sec": "SEC",
        "cftc": "CFTC",
        "federal reserve": "Federal Reserve",
        "defi": "DeFi",
        "nft": "NFT",
        "cbdc": "CBDC",
        "stablecoin": "stablecoin",
        "binance": "Binance",
        "coinbase": "Coinbase",
        "inflation": "inflation",
        "sanctions": "sanctions",
        "blockchain": "blockchain",
        "crypto": "crypto",
    }
    for kw, label in keyword_map.items():
        if kw in text_lower and label not in found:
            found.append(label)
    return found


def deduplicate(articles: list[dict]) -> list[dict]:
    """Remove duplicate articles by title similarity."""
    seen_titles = set()
    unique = []
    for article in articles:
        title_key = re.sub(r'[^\w]', '', article["title"].lower())[:60]
        if title_key not in seen_titles and len(article["title"]) > 10:
            seen_titles.add(title_key)
            unique.append(article)
    return unique


def score_article(article: dict) -> float:
    """Score article by relevance and engagement."""
    score = 0.0
    title = article.get("title", "").lower()

    # Political + crypto = high priority
    political_terms = ["trump", "biden", "congress", "senate", "sec", "cftc", "ban", "law", "regulation", "government", "fed", "central bank"]
    crypto_terms = ["bitcoin", "btc", "ethereum", "crypto", "defi", "blockchain"]

    has_political = any(t in title for t in political_terms)
    has_crypto = any(t in title for t in crypto_terms)

    if has_political and has_crypto:
        score += 10
    elif has_political:
        score += 5
    elif has_crypto:
        score += 3

    # Boost for hot votes (CryptoPanic)
    votes = article.get("votes", {})
    score += votes.get("positive", 0) * 0.1
    score += votes.get("important", 0) * 0.5

    # Boost recent news
    if article.get("published_at"):
        try:
            pub = datetime.fromisoformat(article["published_at"].replace("Z", "+00:00"))
            hours_ago = (datetime.now(timezone.utc) - pub).total_seconds() / 3600
            score += max(0, 5 - hours_ago * 0.5)
        except Exception:
            pass

    return score


def collect_all_news() -> list[dict]:
    """Main function: collect, deduplicate and rank all news."""
    logger.info("Collecting news from all sources...")

    all_articles = []
    all_articles.extend(fetch_cryptopanic_news())
    all_articles.extend(fetch_rss_news())
    all_articles.extend(fetch_newsapi_crypto())

    unique = deduplicate(all_articles)
    ranked = sorted(unique, key=score_article, reverse=True)

    logger.info(f"Collected {len(all_articles)} articles, {len(unique)} unique, top {min(5, len(ranked))} selected")
    return ranked[:5]  # Return top 5 for copywriting
