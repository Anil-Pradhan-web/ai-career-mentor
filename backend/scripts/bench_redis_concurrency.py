"""
Concurrency benchmark for atomic quota reservation (`app.core.rate_limit`).

Runs synchronized multi-threaded bursts against either:
  - Real Redis (default): requires `REDIS_URL` in environment or `backend/.env`
  - In-memory fallback (`--mode memory`): offline verification without Redis

Safety guarantees:
  - Never prints `REDIS_URL`, tokens, or hostnames.
  - Uses unique `bench-<run_id>-*` user IDs and deletes only its own keys on exit.
  - Never runs FLUSHDB / FLUSHALL or modifies existing user data.
  - Keeps TLS verification strictly enabled (`--use-certifi` only selects certifi's CA bundle).

Usage (from `backend/`):
  python scripts/bench_redis_concurrency.py
  python scripts/bench_redis_concurrency.py --use-certifi
  python scripts/bench_redis_concurrency.py --mode memory
"""
from __future__ import annotations

import argparse
import os
import statistics
import sys
import threading
import time
import uuid
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Benchmark atomic daily quota concurrency.")
    parser.add_argument(
        "--mode",
        choices=("redis", "memory"),
        default="redis",
        help="Target backend: real Redis via REDIS_URL (default) or in-memory fallback.",
    )
    parser.add_argument(
        "--use-certifi",
        action="store_true",
        help="Point SSL_CERT_FILE to certifi's CA bundle (useful on Windows with stale OS roots).",
    )
    parser.add_argument(
        "--n100-memory",
        action="store_true",
        help="Also include a 100-thread burst in memory mode (enabled automatically for --mode memory).",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()

    if args.use_certifi:
        import certifi

        os.environ.setdefault("SSL_CERT_FILE", certifi.where())

    os.chdir(BACKEND_DIR)
    load_dotenv(BACKEND_DIR / ".env", override=False)

    if args.mode == "redis":
        raw_url = (os.getenv("REDIS_URL") or "").strip()
        if not raw_url:
            print("ERROR: REDIS_URL is missing or empty. Set it in backend/.env or run with --mode memory.")
            return 2
        scheme = raw_url.split("://", 1)[0] if "://" in raw_url else "unknown"
        print(f"Target: real Redis (scheme={scheme}, value hidden)")
        # Non-debug, non-test env ensures rate_limit connects to REDIS_URL.
        os.environ["APP_ENV"] = "staging"
        os.environ["DEBUG"] = "false"
    else:
        print("Target: in-memory fallback (redis_client=None)")
        os.environ["APP_ENV"] = "test"
        os.environ["DEBUG"] = "false"
        os.environ["REDIS_URL"] = ""

    os.environ["DATABASE_URL"] = "sqlite:///:memory:"
    os.environ["SECRET_KEY"] = "bench-local-key-not-used-for-production-123456"

    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    import redis
    from fastapi import HTTPException
    from app.core import rate_limit

    rc = None
    if args.mode == "redis":
        rc = rate_limit.redis_client
        if not (rc and isinstance(rc, redis.Redis)):
            print("ERROR: Failed to connect to Redis (check REDIS_URL, network, or try --use-certifi).")
            return 3
        t_ping = time.perf_counter()
        pong = rc.ping()
        print(f"Redis PING ok={pong} ({(time.perf_counter() - t_ping) * 1000:.1f} ms)")
    else:
        rate_limit.redis_client = None
        rate_limit.reset_in_memory_fallbacks()

    run_id = uuid.uuid4().hex[:8]
    created_keys: set[str] = set()
    key_lock = threading.Lock()
    failures: list[str] = []

    def track(uid: str, feature: str) -> None:
        if args.mode != "redis":
            return
        today = rate_limit._get_today_str()
        with key_lock:
            created_keys.add(f"usage:{uid}:{feature}:{today}")
            created_keys.add(f"usage_inflight:{uid}:{feature}")
            created_keys.add(f"usage_block:{uid}:{feature}")

    def run_same_user(n_threads: int, limit: int, feature: str = "linkedin") -> None:
        uid = f"bench-{run_id}-u{n_threads}-l{limit}"
        track(uid, feature)
        if args.mode == "memory":
            rate_limit.reset_in_memory_fallbacks()

        barrier = threading.Barrier(n_threads)
        allowed: list[str] = []
        blocked = 0
        errors: list[str] = []
        latencies_ms: list[float] = []
        lock = threading.Lock()

        def worker() -> None:
            nonlocal blocked
            t0 = 0.0
            try:
                barrier.wait(timeout=15)
                t0 = time.perf_counter()
                tok = rate_limit.reserve_daily_quota(uid, feature, limit=limit, ttl_seconds=60)
                dt = (time.perf_counter() - t0) * 1000
                with lock:
                    allowed.append(str(tok))
                    latencies_ms.append(dt)
            except HTTPException as exc:
                dt = (time.perf_counter() - t0) * 1000 if t0 else 0.0
                if exc.status_code == 429:
                    with lock:
                        blocked += 1
                        latencies_ms.append(dt)
                else:
                    with lock:
                        errors.append(f"HTTP {exc.status_code}: {exc.detail}")
            except Exception as exc:
                with lock:
                    errors.append(f"{type(exc).__name__}: {exc}")

        threads = [threading.Thread(target=worker) for _ in range(n_threads)]
        t_all = time.perf_counter()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        total_ms = (time.perf_counter() - t_all) * 1000

        zcard_info = ""
        zcard_val = None
        if rc is not None:
            zcard_val = rc.zcard(f"usage_inflight:{uid}:{feature}")
            zcard_info = f" redis_zcard={zcard_val}"

        for tok in allowed:
            rate_limit.release_daily_quota(uid, feature, tok)

        med = round(statistics.median(latencies_ms), 1) if latencies_ms else -1
        overrun = max(0, len(allowed) - limit)
        print(
            f"[same_user n={n_threads} limit={limit}] "
            f"allowed={len(allowed)} blocked_429={blocked} errors={len(errors)} "
            f"overrun={overrun}{zcard_info} total={total_ms:.1f}ms call_med={med}ms"
        )
        if len(allowed) != limit or blocked != (n_threads - limit) or errors or overrun > 0:
            failures.append(f"same_user n={n_threads} limit={limit} failed invariants")
        if zcard_val is not None and zcard_val != limit:
            failures.append(f"same_user n={n_threads} limit={limit} redis_zcard={zcard_val} != {limit}")

    def run_commit_race(n_threads: int, limit: int = 1, feature: str = "market") -> None:
        uid = f"bench-{run_id}-commit-{n_threads}"
        track(uid, feature)
        if args.mode == "memory":
            rate_limit.reset_in_memory_fallbacks()

        barrier = threading.Barrier(n_threads)
        committed = 0
        blocked = 0
        errors: list[str] = []
        lock = threading.Lock()

        def worker() -> None:
            nonlocal committed, blocked
            tok = None
            try:
                barrier.wait(timeout=15)
                tok = rate_limit.reserve_daily_quota(uid, feature, limit=limit, ttl_seconds=60)
                time.sleep(0.05)
                rate_limit.commit_daily_quota(uid, feature, tok)
                tok = None
                with lock:
                    committed += 1
            except HTTPException as exc:
                if exc.status_code == 429:
                    with lock:
                        blocked += 1
                else:
                    with lock:
                        errors.append(f"HTTP {exc.status_code}: {exc.detail}")
            except Exception as exc:
                with lock:
                    errors.append(f"{type(exc).__name__}: {exc}")
            finally:
                if tok is not None:
                    rate_limit.release_daily_quota(uid, feature, tok)

        threads = [threading.Thread(target=worker) for _ in range(n_threads)]
        t_all = time.perf_counter()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        total_ms = (time.perf_counter() - t_all) * 1000

        used = rate_limit.get_usage(uid, feature)
        overrun = max(0, used - limit)
        print(
            f"[same_user_commit n={n_threads} limit={limit}] "
            f"committed={committed} final_used={used} blocked_429={blocked} "
            f"errors={len(errors)} overrun={overrun} total={total_ms:.1f}ms"
        )
        if committed != limit or used != limit or blocked != (n_threads - limit) or errors:
            failures.append(f"same_user_commit n={n_threads} limit={limit} failed invariants")

    def run_multi_user(n_users: int, limit: int = 1, feature: str = "linkedin") -> None:
        uids = [f"bench-{run_id}-mu-{i}" for i in range(n_users)]
        for u in uids:
            track(u, feature)
        if args.mode == "memory":
            rate_limit.reset_in_memory_fallbacks()

        barrier = threading.Barrier(n_users)
        allowed: list[tuple[str, str]] = []
        blocked = 0
        errors: list[str] = []
        latencies_ms: list[float] = []
        lock = threading.Lock()

        def worker(u: str) -> None:
            nonlocal blocked
            try:
                barrier.wait(timeout=15)
                t0 = time.perf_counter()
                tok = rate_limit.reserve_daily_quota(u, feature, limit=limit, ttl_seconds=60)
                dt = (time.perf_counter() - t0) * 1000
                with lock:
                    allowed.append((u, str(tok)))
                    latencies_ms.append(dt)
            except HTTPException as exc:
                if exc.status_code == 429:
                    with lock:
                        blocked += 1
                else:
                    with lock:
                        errors.append(f"HTTP {exc.status_code}: {exc.detail}")
            except Exception as exc:
                with lock:
                    errors.append(f"{type(exc).__name__}: {exc}")

        threads = [threading.Thread(target=worker, args=(u,)) for u in uids]
        t_all = time.perf_counter()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        total_ms = (time.perf_counter() - t_all) * 1000

        for u, tok in allowed:
            rate_limit.release_daily_quota(u, feature, tok)

        med = round(statistics.median(latencies_ms), 1) if latencies_ms else -1
        print(
            f"[multi_user n={n_users} limit={limit}] "
            f"allowed={len(allowed)} blocked_429={blocked} errors={len(errors)} "
            f"total={total_ms:.1f}ms call_med={med}ms"
        )
        if len(allowed) != n_users or blocked != 0 or errors:
            failures.append(f"multi_user n={n_users} limit={limit} failed invariants")

    def run_release_restore() -> None:
        uid = f"bench-{run_id}-rel"
        feature = "linkedin"
        track(uid, feature)
        if args.mode == "memory":
            rate_limit.reset_in_memory_fallbacks()

        tok1 = rate_limit.reserve_daily_quota(uid, feature, limit=1, ttl_seconds=60)
        got_429 = False
        try:
            rate_limit.reserve_daily_quota(uid, feature, limit=1, ttl_seconds=60)
        except HTTPException as exc:
            got_429 = exc.status_code == 429
        rate_limit.release_daily_quota(uid, feature, tok1)
        tok2 = rate_limit.reserve_daily_quota(uid, feature, limit=1, ttl_seconds=60)
        rate_limit.release_daily_quota(uid, feature, tok2)
        ok = bool(tok1) and got_429 and bool(tok2)
        print(f"[release_restore] first={bool(tok1)} second_429={got_429} restored={bool(tok2)}")
        if not ok:
            failures.append("release_restore failed invariants")

    try:
        print(f"=== Atomic Quota Concurrency Benchmark (mode={args.mode}, run_id={run_id}) ===")
        run_same_user(25, limit=1)
        if args.mode == "redis":
            time.sleep(2)
        run_same_user(50, limit=1)
        if args.mode == "memory" or args.n100_memory:
            run_same_user(100, limit=1)
        if args.mode == "redis":
            time.sleep(2)
        run_same_user(25, limit=5)
        if args.mode == "redis":
            time.sleep(2)
        run_commit_race(25, limit=1)
        if args.mode == "redis":
            time.sleep(2)
        run_multi_user(20, limit=1)
        run_release_restore()
    finally:
        if rc is not None and created_keys:
            keys_list = sorted(created_keys)
            deleted = 0
            for i in range(0, len(keys_list), 50):
                deleted += rc.delete(*keys_list[i:i + 50])
            print(f"[cleanup] tracked_keys={len(keys_list)} deleted_existing={deleted}")

    if failures:
        print("FAILED:", "; ".join(failures))
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
