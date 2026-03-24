import redis.asyncio as aioredis
import os

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
TTL_SECONDS = 3600  # cache entries live for 1 hour

redis_client = aioredis.from_url(REDIS_URL, decode_responses=True)

async def get_url(code: str) -> str | None:
    return await redis_client.get(f"url:{code}")

async def set_url(code: str, original_url: str):
    await redis_client.setex(f"url:{code}", TTL_SECONDS, original_url)

async def increment_click(code: str):
    """Increment click counter in Redis — batch-flush to DB later."""
    await redis_client.incr(f"clicks:{code}")

async def get_pending_clicks(code: str) -> int:
    val = await redis_client.getdel(f"clicks:{code}")
    return int(val) if val else 0