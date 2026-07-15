"""
Redis client for caching and pub/sub.
"""

import redis.asyncio as aioredis

from app.config import settings

# Global Redis client — initialized on app startup
redis_client: aioredis.Redis | None = None


async def init_redis() -> aioredis.Redis:
    """Initialize the global Redis connection."""
    global redis_client
    redis_client = aioredis.from_url(
        settings.REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
    )
    # Test the connection
    await redis_client.ping()
    return redis_client


async def close_redis():
    """Close the global Redis connection."""
    global redis_client
    if redis_client:
        await redis_client.close()
        redis_client = None


def get_redis() -> aioredis.Redis:
    """Get the global Redis client. Raises if not initialized."""
    if redis_client is None:
        raise RuntimeError("Redis client is not initialized. Call init_redis() first.")
    return redis_client


import json


async def get_cached_config(project_slug: str, env_slug: str) -> dict | None:
    """Retrieve configuration from Redis cache. Fails silently."""
    try:
        client = get_redis()
        key = f"config:{project_slug}:{env_slug}"
        data = await client.get(key)
        if data:
            return json.loads(data)
    except Exception as e:
        print(f"⚠️ Redis read error: {e}")
    return None


async def set_cached_config(project_slug: str, env_slug: str, config_data: dict, ttl: int = 300) -> None:
    """Store configuration in Redis cache with TTL. Fails silently."""
    try:
        client = get_redis()
        key = f"config:{project_slug}:{env_slug}"
        await client.setex(key, ttl, json.dumps(config_data))
    except Exception as e:
        print(f"⚠️ Redis write error: {e}")


async def delete_cached_config(project_slug: str, env_slug: str) -> None:
    """Remove configuration from Redis cache. Fails silently."""
    try:
        client = get_redis()
        key = f"config:{project_slug}:{env_slug}"
        await client.delete(key)
    except Exception as e:
        print(f"⚠️ Redis delete error: {e}")

