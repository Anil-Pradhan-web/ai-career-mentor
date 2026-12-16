"""
Per-user daily AI feature rate limiter.

Uses Redis (Upstash) to track usage across multiple workers and restarts.
Falls back cleanly to in-memory tracking with expiration if Redis is offline or not configured.

Bypassed if settings.DEBUG is True (Local machine testing).
"""

import os
import threading
import time
import uuid
from datetime import timezone, datetime, timedelta
from typing import Optional
from fastapi import HTTPException, status
from loguru import logger
import redis
from app.core.config import settings

# ── Limits config ─────────────────────────────────────────────────────────────
DAILY_LIMITS: dict[str, int] = {
    "interview": settings.DAILY_LIMIT_INTERVIEW,
    "resume": settings.DAILY_LIMIT_RESUME,
    "roadmap": settings.DAILY_LIMIT_ROADMAP,
    "linkedin": settings.DAILY_LIMIT_LINKEDIN,
    "market": settings.DAILY_LIMIT_MARKET,
}

GAP_BLOCK_DAYS: dict[str, int] = {
    feature: days
    for feature, days in {
        "interview": settings.GAP_BLOCK_DAYS_INTERVIEW,
        "roadmap": settings.GAP_BLOCK_DAYS_ROADMAP,
        "resume": settings.GAP_BLOCK_DAYS_RESUME,
        "linkedin": settings.GAP_BLOCK_DAYS_LINKEDIN,
    }.items()
    if days and days > 0
}


def _gap_block_days(feature: str) -> int:
    days = GAP_BLOCK_DAYS.get(feature, 0)
    return int(days) if isinstance(days, int) and days > 0 else 0

# ── Redis Connection ──────────────────────────────────────────────────────────
REDIS_URL = settings.REDIS_URL or os.getenv("REDIS_URL", "")
redis_client = None

if REDIS_URL and not settings.DEBUG and settings.APP_ENV not in ("test", "testing"):
    try:
        # Add 3s timeout to prevent startup hang on slow networks
        redis_client = redis.from_url(
            REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3,
        )
        redis_client.ping()
        logger.info("Upstash Redis connection established for rate limiting.")
    except Exception as e:
        logger.error(f"Failed to connect to Redis: {e}. Falling back to in-memory.")
        redis_client = None

# ── In-memory Fallback ────────────────────────────────────────────────────────
_usage_lock = threading.Lock()
_usage_fallback: dict[str, dict[str, dict]] = {}
_usage_block_fallback: dict[str, dict[str, dict]] = {}
_inflight_fallback: dict[str, dict[str, list[tuple[str, float]]]] = {}

_ATOMIC_INCREMENT_LUA = """
local new_val = redis.call('INCR', KEYS[1])
if new_val == 1 then
  redis.call('EXPIRE', KEYS[1], tonumber(ARGV[1]))
end
local limit = tonumber(ARGV[2])
local block_days = tonumber(ARGV[3])
if block_days > 0 and new_val >= limit and KEYS[2] ~= '' then
  redis.call('SETEX', KEYS[2], block_days * 86400, 'blocked')
end
return new_val
"""

_ATOMIC_RESERVE_LUA = """
if KEYS[3] ~= '' and redis.call('EXISTS', KEYS[3]) == 1 then
  return -2
end
local used = tonumber(redis.call('GET', KEYS[1]) or '0')
local now = tonumber(ARGV[1])
local ttl = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
redis.call('ZREMRANGEBYSCORE', KEYS[2], '-inf', now)
local inflight = redis.call('ZCARD', KEYS[2])
if used + inflight >= limit then
  return -1
end
redis.call('ZADD', KEYS[2], now + ttl, ARGV[4])
redis.call('EXPIRE', KEYS[2], ttl)
return 1
"""


def _get_today_str() -> str:
    """Current UTC date string (YYYY-MM-DD)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def reset_in_memory_fallbacks() -> None:
    """Reset all in-memory usage, inflight, and block fallback tracking dictionaries."""
    with _usage_lock:
        _usage_fallback.clear()
        _usage_block_fallback.clear()
        _inflight_fallback.clear()


# Alias for test suite compatibility
reset_limits = reset_in_memory_fallbacks


def get_usage(user_id: str | int, feature: str) -> int:
    """Return how many times this user has used this feature today."""
    uid = str(user_id)
    today = _get_today_str()
    key = f"usage:{uid}:{feature}:{today}"

    if redis_client:
        try:
            val = redis_client.get(key)
            return int(val) if val else 0
        except Exception as e:
            logger.error(f"Redis get error: {e}. Falling back to in-memory.")

    with _usage_lock:
        bucket = _usage_fallback.get(uid, {}).get(feature)
        if not bucket or bucket["date"] != today:
            return 0
        return bucket["count"]


def increment_usage(user_id: str | int, feature: str) -> int:
    """Atomically increment counter for this user/feature. Returns new count."""
    uid = str(user_id)
    today = _get_today_str()
    key = f"usage:{uid}:{feature}:{today}"
    days = _gap_block_days(feature)
    limit = DAILY_LIMITS.get(feature, 1)

    if redis_client:
        try:
            if isinstance(redis_client, redis.Redis):
                block_key = f"usage_block:{uid}:{feature}" if days > 0 else ""
                new_count = int(redis_client.eval(_ATOMIC_INCREMENT_LUA, 2, key, block_key, 86400, limit, days))
                logger.info(f"[rate_limit] Redis atomic increment: user={uid} feature={feature} count={new_count}")
                return new_count

            new_count = redis_client.incr(key)
            if new_count == 1:
                redis_client.expire(key, timedelta(days=1))

            logger.info(f"[rate_limit] Redis increment: user={uid} feature={feature} count={new_count}")

            if days > 0 and new_count >= limit:
                seconds = days * 24 * 3600
                try:
                    redis_client.set(f"usage_block:{uid}:{feature}", "blocked", ex=seconds)
                    logger.info(f"[rate_limit] Set {days}-day gap block for user={uid} feature={feature} (limit reached)")
                except Exception as e:
                    logger.error(f"Redis setex block error: {e}")

            return int(new_count)
        except Exception as e:
            logger.error(f"Redis incr error: {e}. Falling back to in-memory increment.")

    with _usage_lock:
        if uid not in _usage_fallback:
            _usage_fallback[uid] = {}

        bucket = _usage_fallback[uid].get(feature)
        if not bucket or bucket["date"] != today:
            _usage_fallback[uid][feature] = {"date": today, "count": 0}

        _usage_fallback[uid][feature]["count"] += 1
        new_count = _usage_fallback[uid][feature]["count"]

        logger.info(f"[rate_limit] In-memory increment: user={uid} feature={feature} count={new_count}")

        if days > 0 and new_count >= limit:
            if uid not in _usage_block_fallback:
                _usage_block_fallback[uid] = {}
            _usage_block_fallback[uid][feature] = {
                "expires_at": datetime.now(timezone.utc) + timedelta(days=days)
            }
            logger.info(f"[rate_limit] Set in-memory {days}-day gap block for user={uid} feature={feature} (limit reached)")

        return new_count


def _raise_limit_http_exception(feature: str, limit: int, is_gap_block: bool, days: int, custom_detail: Optional[str] = None) -> None:
    if custom_detail:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=custom_detail)
    feature_display = feature.replace("_", " ").title()
    if is_gap_block:
        day_str = f"{days} days" if days > 1 else "day"
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"{feature_display} can only be accessed once every {day_str}. Please try again later.",
        )
    unit = "use" if limit == 1 else "uses"
    raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=(
            f"Your daily limit for {feature_display} has been reached "
            f"({limit} {unit}/day). Please try again tomorrow."
        ),
    )


def reserve_daily_quota(
    user_id: str | int,
    feature: str,
    limit: Optional[int] = None,
    ttl_seconds: int = 180,
    limit_detail: Optional[str] = None,
) -> Optional[str]:
    """Atomically reserve an inflight quota slot so concurrent calls cannot bypass daily caps."""
    if settings.DEBUG:
        return "debug-bypass"

    effective_limit = limit if limit is not None else DAILY_LIMITS.get(feature)
    if effective_limit is None:
        return None

    uid = str(user_id)
    today = _get_today_str()
    days = _gap_block_days(feature)
    token = uuid.uuid4().hex
    now = time.time()

    if redis_client and isinstance(redis_client, redis.Redis):
        try:
            usage_key = f"usage:{uid}:{feature}:{today}"
            inflight_key = f"usage_inflight:{uid}:{feature}"
            block_key = f"usage_block:{uid}:{feature}" if days > 0 else ""
            res = int(redis_client.eval(_ATOMIC_RESERVE_LUA, 3, usage_key, inflight_key, block_key, now, ttl_seconds, effective_limit, token))
            if res == -2:
                _raise_limit_http_exception(feature, effective_limit, True, days, limit_detail)
            if res == -1:
                _raise_limit_http_exception(feature, effective_limit, False, days, limit_detail)
            return token
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Redis atomic reserve error: {e}. Falling back to in-memory reservation.")

    with _usage_lock:
        if days > 0:
            block = _usage_block_fallback.get(uid, {}).get(feature)
            if block:
                if datetime.now(timezone.utc) < block["expires_at"]:
                    _raise_limit_http_exception(feature, effective_limit, True, days, limit_detail)
                _usage_block_fallback.get(uid, {}).pop(feature, None)

        bucket = _usage_fallback.get(uid, {}).get(feature)
        used = bucket["count"] if (bucket and bucket["date"] == today) else 0

        user_inflight = _inflight_fallback.setdefault(uid, {})
        entries = [(t, exp) for t, exp in user_inflight.get(feature, []) if exp > now]
        if used + len(entries) >= effective_limit:
            user_inflight[feature] = entries
            _raise_limit_http_exception(feature, effective_limit, False, days, limit_detail)

        entries.append((token, now + ttl_seconds))
        user_inflight[feature] = entries
        return token


def release_daily_quota(user_id: str | int, feature: str, token: Optional[str]) -> None:
    """Release an uncommitted inflight reservation (e.g. on LLM fallback or request failure)."""
    if not token or token == "debug-bypass":
        return
    uid = str(user_id)
    if redis_client and isinstance(redis_client, redis.Redis):
        try:
            redis_client.zrem(f"usage_inflight:{uid}:{feature}", token)
            return
        except Exception as e:
            logger.error(f"Redis release error: {e}")

    with _usage_lock:
        entries = _inflight_fallback.get(uid, {}).get(feature)
        if entries:
            _inflight_fallback[uid][feature] = [(t, exp) for t, exp in entries if t != token]


def commit_daily_quota(user_id: str | int, feature: str, token: Optional[str]) -> int:
    """Release inflight reservation and commit permanent daily usage increment."""
    release_daily_quota(user_id, feature, token)
    return increment_usage(user_id, feature)


def check_daily_limit(user_id: str | int, feature: str) -> None:
    """
    Check if user has exceeded their daily limit for this feature.
    Raises HTTP 429 if limit is reached.
    """
    if settings.DEBUG:
        return

    uid = str(user_id)
    feature_display = feature.replace("_", " ").title()

    # Check multi-day gap block
    days = _gap_block_days(feature)
    if days > 0:
        day_str = f"{days} days" if days > 1 else "day"
        checked_block = False

        if redis_client:
            try:
                block_exists = redis_client.exists(f"usage_block:{uid}:{feature}")
                if block_exists:
                    logger.warning(f"[rate_limit] {days}-DAY GAP ACTIVE user={user_id} feature={feature}")
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail=f"{feature_display} can only be accessed once every {day_str}. Please try again later.",
                    )
                checked_block = True
            except HTTPException:
                raise
            except Exception as e:
                logger.error(f"Redis block check error: {e}. Falling back to in-memory block check.")

        if not checked_block:
            with _usage_lock:
                block = _usage_block_fallback.get(uid, {}).get(feature)
                if block:
                    now = datetime.now(timezone.utc)
                    if now < block["expires_at"]:
                        logger.warning(f"[rate_limit] In-memory {days}-day gap active user={user_id} feature={feature}")
                        raise HTTPException(
                            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail=f"{feature_display} can only be accessed once every {day_str}. Please try again later.",
                        )
                    else:
                        _usage_block_fallback.get(uid, {}).pop(feature, None)

    if feature not in DAILY_LIMITS:
        return

    limit = DAILY_LIMITS[feature]
    current = get_usage(user_id, feature)

    if current >= limit:
        unit = "use" if limit == 1 else "uses"
        logger.warning(f"[rate_limit] LIMIT REACHED user={user_id} feature={feature} limit={limit}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Your daily limit for {feature_display} has been reached "
                f"({limit} {unit}/day). Please try again tomorrow."
            ),
        )


def is_gap_blocked(user_id: str | int, feature: str) -> bool:
    """Return True if the user is currently under a gap block for this feature."""
    if settings.DEBUG:
        return False
    if _gap_block_days(feature) <= 0:
        return False

    uid = str(user_id)
    if redis_client:
        try:
            return bool(redis_client.exists(f"usage_block:{uid}:{feature}"))
        except Exception as e:
            logger.error(f"Redis gap block check error: {e}. Falling back to in-memory.")

    with _usage_lock:
        block = _usage_block_fallback.get(uid, {}).get(feature)
        if block:
            if datetime.now(timezone.utc) < block["expires_at"]:
                return True
            _usage_block_fallback.get(uid, {}).pop(feature, None)

    return False


def get_gap_block_remaining_seconds(user_id: str | int, feature: str) -> Optional[int]:
    """Return seconds remaining on a gap block for this feature, or None if not blocked."""
    if settings.DEBUG or _gap_block_days(feature) <= 0:
        return None

    uid = str(user_id)
    if redis_client:
        try:
            ttl = redis_client.ttl(f"usage_block:{uid}:{feature}")
            return int(ttl) if ttl and ttl > 0 else None
        except Exception as e:
            logger.error(f"Redis block ttl error: {e}. Falling back to in-memory.")

    with _usage_lock:
        block = _usage_block_fallback.get(uid, {}).get(feature)
        if block:
            remaining = (block["expires_at"] - datetime.now(timezone.utc)).total_seconds()
            if remaining > 0:
                return int(remaining)
            _usage_block_fallback.get(uid, {}).pop(feature, None)

    return None
