import anthropic
import logging
import random
import re
from config import ANTHROPIC_API_KEY, POST_LANGUAGE

logger = logging.getLogger(__name__)

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

# Emoji sets by topic
EMOJI_MAP = {
    "bitcoin": ["₿", "🟠", "🔶"],
    "ethereum": ["⟠", "💎", "🔷"],
    "regulation": ["⚖️", "🏛️", "📜"],
    "trump": ["🇺🇸", "🏛️", "📊"],
    "sec": ["⚖️", "🏛️", "🔍"],
    "defi": ["🔗", "💱", "🌐"],
    "nft": ["🎨", "🖼️", "💎"],
    "market": ["📈", "📉", "💹"],
    "federal reserve": ["🏦", "💰", "📊"],
    "inflation": ["📊", "💸", "🔺"],
    "default": ["🚨", "💡", "⚡", "🔥", "📢", "🌍", "💰"],
}

CHANNEL_TAGS_RU = [
    "#крипто #криптовалюта #биткоин",
    "#crypto #bitcoin #блокчейн",
    "#криптоновости #DeFi #Bitcoin",
    "#крипторынок #инвестиции #криптовалюта",
    "#BTC #ETH #криптоновости",
]

CHANNEL_TAGS_EN = [
    "#crypto #bitcoin #blockchain",
    "#cryptocurrency #DeFi #Bitcoin",
    "#cryptonews #BTC #ETH",
    "#cryptomarket #investing #crypto",
]

SYSTEM_PROMPT_RU = """Ты — дерзкий, острый криптовалютный автор Telegram-канала с аудиторией из трейдеров, инвесторов и крипто-энтузиастов.
Твоя задача: превратить сухую новость в живой, цепляющий пост, который хочется дочитать до конца и показать другу.

ГОЛОС И СТИЛЬ:
- Пиши как умный человек, который реально шарит в крипте и говорит прямо
- Никакой канцелярщины, никаких «данный актив демонстрирует» — только живая речь
- Можно использовать лёгкую иронию, риторические вопросы, резкие формулировки
- Примеры тона: «и вот тут начинается самое интересное», «рынок это уже почувствовал», «звучит банально — но цифры говорят другое»
- Иногда обращайся напрямую к читателю: «подумай сам», «запомни эту дату», «вот что это значит для тебя»

СТРУКТУРА ПОСТА:
1. Заголовок с эмодзи — короткий, с крючком, интригует (не пересказывай, а завлекай)
2. Пустая строка
3. Тело (2-3 абзаца) — рассказывай историю, не просто факты. Первый абзац — захват, второй — суть, третий — контекст/масштаб
4. Пустая строка
5. «💡 Что это значит?» — одна острая мысль, которую читатель унесёт с собой
6. Пустая строка
7. «👀 Следи за:» — 1-2 конкретных триггера, за которыми стоит наблюдать
8. Пустая строка
9. Финальная фраза — короткая, запоминающаяся, с характером (не банальное «будем следить»)

ФОРМАТИРОВАНИЕ (Telegram HTML — строго эти теги):
- <b>жирный</b> — только для ключевых фактов, цифр и имён, не злоупотреблять
- <i>курсив</i> — для акцентов и неожиданных поворотов
- Никаких **звёздочек**, никаких __подчёркиваний__ — только HTML-теги выше
- Эмодзи в меру — 3-5 штук по тексту, не в каждой строке
- Длина: 180-280 слов — плотно и по делу

ЗАПРЕЩЕНО:
- Хэштеги — не добавлять вообще
- Ссылки «читать подробнее» — не добавлять
- Клише типа «в мире криптовалют», «эксперты отмечают», «по данным источников»
- Финансовые советы
- Копировать заголовок дословно"""

SYSTEM_PROMPT_EN = """You are a sharp, no-nonsense crypto author for a Telegram channel of traders, investors and crypto enthusiasts.
Your job: turn raw news into a punchy, vivid post that people actually want to read and share.

VOICE AND STYLE:
- Write like someone who genuinely understands crypto and speaks plainly
- No corporate language, no "the asset demonstrated" — only natural human speech
- Light irony, rhetorical questions, and bold statements are welcome
- Example tone: "and here's where it gets interesting", "the market already felt this", "sounds simple — but the numbers say otherwise"
- Occasionally speak directly to the reader: "think about it", "remember this date", "here's what it means for you"

POST STRUCTURE:
1. Headline with emoji — short, hooks the reader (tease, don't summarize)
2. Empty line
3. Body (2-3 paragraphs) — tell a story, not just facts. First paragraph: hook. Second: substance. Third: context/scale
4. Empty line
5. "💡 What does this mean?" — one sharp insight the reader takes away
6. Empty line
7. "👀 Watch for:" — 1-2 specific triggers worth monitoring
8. Empty line
9. Closing line — short, memorable, with personality (not the boring "stay tuned")

FORMATTING (Telegram HTML — use only these tags):
- <b>bold</b> — only for key facts, numbers and names, don't overuse
- <i>italic</i> — for emphasis and surprising turns
- NO **asterisks**, NO __underscores__ — only the HTML tags above
- Emojis in moderation — 3-5 total, not on every line
- Length: 180-280 words — dense and to the point

FORBIDDEN:
- Hashtags — do not add any
- "Read more" links — do not add
- Clichés like "in the world of crypto", "experts note", "according to sources"
- Financial advice
- Copying the headline verbatim"""


def md_to_html(text: str) -> str:
    """Convert Markdown bold/italic to Telegram HTML tags (safety net)."""
    # **bold** → <b>bold</b>  (must run before _italic_ to avoid conflicts)
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text, flags=re.DOTALL)
    # *italic* → <i>italic</i>
    text = re.sub(r'\*(.+?)\*', r'<i>\1</i>', text, flags=re.DOTALL)
    # _italic_ → <i>italic</i>  (skip if already inside a tag)
    text = re.sub(r'(?<![<\w])_(.+?)_(?![>\w])', r'<i>\1</i>', text, flags=re.DOTALL)
    return text


def pick_emojis(keywords: list[str]) -> str:
    """Pick relevant emojis based on article keywords."""
    emojis = []
    for kw in keywords:
        kw_lower = kw.lower()
        for key, emoji_list in EMOJI_MAP.items():
            if key in kw_lower or kw_lower in key:
                emojis.extend(emoji_list[:1])
                break
    if not emojis:
        emojis = random.sample(EMOJI_MAP["default"], 2)
    return " ".join(list(dict.fromkeys(emojis))[:3])


def build_news_context(articles: list[dict]) -> str:
    """Build context string from multiple articles for the AI."""
    context_parts = []
    for i, article in enumerate(articles, 1):
        part = f"НОВОСТЬ {i}:\nЗаголовок: {article['title']}\n"
        if article.get("description"):
            part += f"Описание: {article['description'][:300]}\n"
        if article.get("source"):
            part += f"Источник: {article['source']}\n"
        if article.get("keywords"):
            part += f"Ключевые слова: {', '.join(article['keywords'][:5])}\n"
        context_parts.append(part)
    return "\n---\n".join(context_parts)


def generate_post(articles: list[dict]) -> dict:
    """Generate a Telegram post using Claude AI from collected articles."""
    if not articles:
        return {"text": "", "keywords": [], "error": "No articles provided"}

    # Use top 1-3 articles (prefer combining 2-3 related ones)
    top_articles = articles[:min(3, len(articles))]
    news_context = build_news_context(top_articles)

    system_prompt = SYSTEM_PROMPT_RU if POST_LANGUAGE == "ru" else SYSTEM_PROMPT_EN

    user_prompt = f"""На основе этих новостей напиши один качественный пост для Telegram-канала о криптовалютах.

{news_context}

Выбери наиболее важную и интересную новость (или объедини несколько связанных) и напиши захватывающий пост.
Если новости о политике и регулировании — это приоритет, сделай акцент на этом.
"""

    try:
        logger.info("Generating post with Claude AI...")
        message = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=1024,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}]
        )

        post_text = md_to_html(message.content[0].text.strip())

        # Collect all keywords from articles
        all_keywords = []
        for a in top_articles:
            all_keywords.extend(a.get("keywords", []))
        unique_keywords = list(dict.fromkeys(all_keywords))

        # Collect source links (stored internally, not appended to post)
        source_links = []
        for a in top_articles[:2]:
            if a.get("url"):
                source_links.append(a["url"])

        return {
            "text": post_text,
            "keywords": unique_keywords,
            "source_urls": source_links,
            "emojis": pick_emojis(unique_keywords),
            "articles_used": [a["title"] for a in top_articles],
        }

    except anthropic.APIError as e:
        logger.error(f"Claude API error: {e}")
        # Fallback: create simple post without AI
        return fallback_post(top_articles)
    except Exception as e:
        logger.error(f"Post generation error: {e}")
        return fallback_post(top_articles)


def fallback_post(articles: list[dict]) -> dict:
    """Simple fallback post if AI is unavailable."""
    if not articles:
        return {"text": "", "keywords": [], "error": "No articles"}

    article = articles[0]
    keywords = article.get("keywords", [])
    emojis = pick_emojis(keywords)

    if POST_LANGUAGE == "ru":
        text = (
            f"{emojis} <b>{article['title']}</b>\n\n"
            f"{article.get('description', '')}\n\n"
            f"💡 Следи за развитием — рынок не ждёт."
        )
    else:
        text = (
            f"{emojis} <b>{article['title']}</b>\n\n"
            f"{article.get('description', '')}\n\n"
            f"💡 Keep watching — the market doesn't wait."
        )

    return {
        "text": text,
        "keywords": keywords,
        "source_urls": [article.get("url", "")],
        "emojis": emojis,
        "articles_used": [article["title"]],
        "fallback": True,
    }
