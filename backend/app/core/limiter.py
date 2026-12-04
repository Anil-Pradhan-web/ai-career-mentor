# Copyright (c) 2026 Anil Pradhan. All rights reserved.
from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from loguru import logger
from app.core.config import settings

def get_real_client_ip(request: Request) -> str:
    """
    Extract real client IP considering forward headers (Cloudflare, Vercel, Nginx, Render).
    Prevents all clients sharing a single proxy IP quota in production.
    """
    # 1. Cloudflare header
    cf_ip = request.headers.get("cf-connecting-ip")
    if cf_ip:
        return cf_ip.strip()

    # 2. Standard X-Forwarded-For header (first hop is the original client)
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        client_ip = forwarded.split(",")[0].strip()
        if client_ip:
            return client_ip

    # 3. Nginx / reverse proxy X-Real-IP header
    real_ip = request.headers.get("x-real-ip")
    if real_ip:
        return real_ip.strip()

    # 4. Fallback to direct client host
    try:
        return get_remote_address(request) or "127.0.0.1"
    except Exception:
        return "127.0.0.1"


def resolve_rate_limit_storage_uri(cfg=settings) -> str:
    """Resolve SlowAPI storage URI from validated settings with safe dev/fallback handling."""
    redis_url = (cfg.REDIS_URL or "").strip()
    if cfg.DEBUG or cfg.APP_ENV in ("development", "test", "testing") or not redis_url:
        return "memory://"
    try:
        import redis
        test_client = redis.from_url(redis_url, socket_connect_timeout=2, socket_timeout=2)
        test_client.ping()
        logger.info("[limiter] SlowAPI successfully connected to Redis storage.")
        return redis_url
    except Exception as e:
        logger.warning(f"[limiter] Redis rate limiting storage unavailable ({e}). Falling back to memory://")
        return "memory://"


# Default limits across endpoints
_limit_rules = ["100000/day"] if settings.DEBUG else ["10000/day", "1000/hour"]
_redis_url = resolve_rate_limit_storage_uri(settings)

# Standard rate limit decorator presets
AUTH_RATE_LIMIT = "15/minute"
AI_FEATURE_RATE_LIMIT = "30/minute"
STANDARD_RATE_LIMIT = "60/minute"

limiter = Limiter(
    key_func=get_real_client_ip,
    default_limits=_limit_rules,
    storage_uri=_redis_url,
)

