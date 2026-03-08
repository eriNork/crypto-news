import requests
import logging
import random
import os
import tempfile
from config import PEXELS_API_KEY, UNSPLASH_ACCESS_KEY, MEDIA_KEYWORDS_MAP

logger = logging.getLogger(__name__)


def get_search_query(keywords: list[str]) -> str:
    """Map article keywords to media search query."""
    keywords_lower = [k.lower() for k in keywords]

    for kw, queries in MEDIA_KEYWORDS_MAP.items():
        if any(kw in k for k in keywords_lower):
            return random.choice(queries)

    return random.choice(MEDIA_KEYWORDS_MAP["default"])


def fetch_pexels_photo(query: str) -> bytes | None:
    """Fetch a relevant photo from Pexels API."""
    if not PEXELS_API_KEY:
        return None

    try:
        headers = {"Authorization": PEXELS_API_KEY}
        params = {
            "query": query,
            "per_page": 15,
            "orientation": "landscape",
            "size": "medium",
        }
        resp = requests.get(
            "https://api.pexels.com/v1/search",
            headers=headers,
            params=params,
            timeout=10
        )
        resp.raise_for_status()
        data = resp.json()

        photos = data.get("photos", [])
        if not photos:
            return None

        # Pick a random photo from top results
        photo = random.choice(photos[:8])
        photo_url = photo["src"]["large"]

        img_resp = requests.get(photo_url, timeout=15)
        img_resp.raise_for_status()
        logger.info(f"Fetched Pexels photo: {photo_url}")
        return img_resp.content

    except Exception as e:
        logger.warning(f"Pexels error: {e}")
        return None


def fetch_unsplash_photo(query: str) -> bytes | None:
    """Fetch a relevant photo from Unsplash API."""
    if not UNSPLASH_ACCESS_KEY:
        return None

    try:
        params = {
            "query": query,
            "per_page": 15,
            "orientation": "landscape",
            "content_filter": "high",
        }
        headers = {"Authorization": f"Client-ID {UNSPLASH_ACCESS_KEY}"}
        resp = requests.get(
            "https://api.unsplash.com/search/photos",
            headers=headers,
            params=params,
            timeout=10
        )
        resp.raise_for_status()
        data = resp.json()

        results = data.get("results", [])
        if not results:
            return None

        photo = random.choice(results[:8])
        photo_url = photo["urls"]["regular"]

        img_resp = requests.get(photo_url, timeout=15)
        img_resp.raise_for_status()
        logger.info(f"Fetched Unsplash photo: {photo_url}")
        return img_resp.content

    except Exception as e:
        logger.warning(f"Unsplash error: {e}")
        return None


def fetch_pexels_video(query: str) -> str | None:
    """Fetch a video URL from Pexels (returns download URL)."""
    if not PEXELS_API_KEY:
        return None

    try:
        headers = {"Authorization": PEXELS_API_KEY}
        params = {
            "query": query,
            "per_page": 10,
            "size": "medium",
        }
        resp = requests.get(
            "https://api.pexels.com/videos/search",
            headers=headers,
            params=params,
            timeout=10
        )
        resp.raise_for_status()
        data = resp.json()

        videos = data.get("videos", [])
        if not videos:
            return None

        video = random.choice(videos[:5])
        # Get HD video file
        video_files = video.get("video_files", [])
        # Sort by quality and prefer medium/HD
        hd_files = [f for f in video_files if f.get("quality") in ("hd", "sd") and f.get("width", 0) <= 1280]
        if not hd_files:
            hd_files = video_files

        if hd_files:
            video_url = hd_files[0]["link"]
            logger.info(f"Found Pexels video: {video_url}")
            return video_url

    except Exception as e:
        logger.warning(f"Pexels video error: {e}")

    return None


def download_video(video_url: str) -> bytes | None:
    """Download video file from URL."""
    try:
        resp = requests.get(video_url, timeout=30, stream=True)
        resp.raise_for_status()

        # Check size limit (Telegram: 50MB for bots)
        content_length = int(resp.headers.get("content-length", 0))
        if content_length > 45 * 1024 * 1024:  # 45MB limit
            logger.warning(f"Video too large: {content_length / 1024 / 1024:.1f}MB")
            return None

        return resp.content
    except Exception as e:
        logger.warning(f"Video download error: {e}")
        return None


def get_media_for_post(keywords: list[str], prefer_video: bool = False) -> dict:
    """
    Main function: get media (photo or video) for a post.
    Returns: {"type": "photo"|"video"|"none", "data": bytes|None}
    """
    query = get_search_query(keywords)
    logger.info(f"Searching media for query: '{query}' (prefer_video={prefer_video})")

    # Randomly decide to use video (30% chance) or photo
    use_video = prefer_video or (random.random() < 0.3)

    if use_video:
        video_url = fetch_pexels_video(query)
        if video_url:
            video_data = download_video(video_url)
            if video_data:
                return {"type": "video", "data": video_data, "query": query}

    # Try Pexels photo first
    photo_data = fetch_pexels_photo(query)
    if photo_data:
        return {"type": "photo", "data": photo_data, "query": query}

    # Fallback to Unsplash
    photo_data = fetch_unsplash_photo(query)
    if photo_data:
        return {"type": "photo", "data": photo_data, "query": query}

    logger.warning("No media found, posting text-only")
    return {"type": "none", "data": None, "query": query}


def save_media_temp(media_data: bytes, media_type: str) -> str | None:
    """Save media to temp file, return path."""
    try:
        suffix = ".mp4" if media_type == "video" else ".jpg"
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
        tmp.write(media_data)
        tmp.close()
        return tmp.name
    except Exception as e:
        logger.error(f"Error saving media: {e}")
        return None


def cleanup_temp_file(filepath: str):
    """Remove temp file after use."""
    try:
        if filepath and os.path.exists(filepath):
            os.remove(filepath)
    except Exception:
        pass
