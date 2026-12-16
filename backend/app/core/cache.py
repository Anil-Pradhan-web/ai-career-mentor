from collections import OrderedDict
import hashlib
import json
import threading
import time
from loguru import logger
from typing import Optional
from app.core.config import settings

CACHE_EXPIRY_SECONDS = 60 * 60 * 24 * 7  # 7 days
CACHE_FALLBACK_MAX_ENTRIES = 256

# Bounded in-memory fallback cache for when Redis is offline or not configured
_cache_lock = threading.Lock()
_cache_fallback: OrderedDict[str, dict] = OrderedDict()


def _generate_key(prefix: str, *args) -> str:
    """Generate a unique SHA-256 hash key based on inputs."""
    raw = "|".join(str(arg).strip().lower() for arg in args)
    hash_obj = hashlib.sha256(raw.encode("utf-8"))
    return f"ai_cache:{prefix}:{hash_obj.hexdigest()}"


def clear_cache_fallback() -> None:
    """Clear in-memory fallback cache (primarily for tests)."""
    with _cache_lock:
        _cache_fallback.clear()


def get_cached_response(prefix: str, *args) -> Optional[dict]:
    """Retrieve cached AI response if it exists."""
    from app.core.rate_limit import redis_client

    # Always bypass cache in local DEBUG mode
    if settings.DEBUG:
        return None

    key = _generate_key(prefix, *args)

    if redis_client:
        try:
            val = redis_client.get(key)
            if val:
                logger.info(f"[cache] Redis HIT: {prefix} ({key[-8:]})")
                return json.loads(val)
        except Exception as e:
            logger.error(f"[cache] Redis GET error: {e}. Falling back to in-memory cache.")

    # Fallback to bounded LRU in-memory cache
    with _cache_lock:
        if key in _cache_fallback:
            entry = _cache_fallback[key]
            if time.time() < entry["expires_at"]:
                _cache_fallback.move_to_end(key)
                logger.info(f"[cache] IN-MEMORY HIT: {prefix} ({key[-8:]})")
                return entry["data"]
            _cache_fallback.pop(key, None)

    return None


def set_cached_response(prefix: str, response: dict, *args) -> None:
    """Save AI response to cache."""
    from app.core.rate_limit import redis_client

    # Never set cache in local DEBUG mode
    if settings.DEBUG:
        return

    key = _generate_key(prefix, *args)
    redis_success = False

    if redis_client:
        try:
            redis_client.set(key, json.dumps(response), ex=CACHE_EXPIRY_SECONDS)
            logger.info(f"[cache] Redis SET: {prefix} ({key[-8:]})")
            redis_success = True
        except Exception as e:
            logger.error(f"[cache] Redis SET error: {e}. Storing in in-memory cache fallback.")

    if not redis_success:
        expires_at = time.time() + CACHE_EXPIRY_SECONDS
        with _cache_lock:
            if key in _cache_fallback:
                _cache_fallback.move_to_end(key)
            while len(_cache_fallback) >= CACHE_FALLBACK_MAX_ENTRIES:
                _cache_fallback.popitem(last=False)
            _cache_fallback[key] = {
                "data": response,
                "expires_at": expires_at,
            }
        logger.info(f"[cache] IN-MEMORY SET: {prefix} ({key[-8:]})")
