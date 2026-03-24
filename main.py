from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
import asyncio

from database import get_db, engine, Base
from models import URL
from schemas import ShortenRequest, ShortenResponse, URLStats
from shortener import encode
from cache import get_url, set_url, increment_click, redis_client, get_pending_clicks
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    asyncio.create_task(flush_clicks_periodically())
    yield
    # shutdown (add cleanup here if needed)
    
app = FastAPI(lifespan=lifespan)

@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    # Start background click-flush task
    asyncio.create_task(flush_clicks_periodically())

# ── Write path ────────────────────────────────────────────────────────────────

@app.post("/shorten", response_model=ShortenResponse)
async def shorten_url(req: ShortenRequest, db: AsyncSession = Depends(get_db)):
    original_url = str(req.url)

    # Insert with a placeholder code first to get the auto-generated ID
    db_url = URL(code="__tmp__", original_url=original_url)
    db.add(db_url)
    await db.flush()  # sends INSERT, gets id, but doesn't commit yet

    # Now encode the real ID into a base62 code
    code = req.custom_code or encode(db_url.id)
    db_url.code = code
    await db.commit()
    await db.refresh(db_url)

    # Warm the cache immediately — this URL will likely be accessed soon
    await set_url(code, original_url)

    return ShortenResponse(
        short_url=f"https://short.ly/{code}",
        code=code,
        original_url=original_url,
    )

# ── Read path (the hot path — 99% of traffic) ─────────────────────────────────

@app.get("/{code}")
async def redirect(code: str, db: AsyncSession = Depends(get_db)):
    # 1. Check Redis first (microseconds)
    cached_url = await get_url(code)
    if cached_url:
        await increment_click(code)          # non-blocking, Redis only
        return RedirectResponse(cached_url, status_code=302)

    # 2. Cache miss — hit the database
    result = await db.execute(select(URL).where(URL.code == code))
    db_url = result.scalar_one_or_none()

    if not db_url:
        raise HTTPException(status_code=404, detail="Short URL not found")

    # 3. Populate cache for next time
    await set_url(code, db_url.original_url)
    await increment_click(code)

    return RedirectResponse(db_url.original_url, status_code=302)

# ── Stats endpoint ────────────────────────────────────────────────────────────

@app.get("/stats/{code}", response_model=URLStats)
async def get_stats(code: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(URL).where(URL.code == code))
    db_url = result.scalar_one_or_none()
    if not db_url:
        raise HTTPException(status_code=404, detail="Not found")
    return URLStats(
        code=db_url.code,
        original_url=db_url.original_url,
        click_count=db_url.click_count,
        created_at=db_url.created_at,
    )

# ── Background task: flush Redis click counts to PostgreSQL ──────────────────

async def flush_clicks_periodically():
    """Every 30s, scan Redis for pending click counts and flush to Postgres."""
    while True:
        await asyncio.sleep(30)
        try:
            # Find all clicks:* keys in Redis
            keys = await redis_client.keys("clicks:*")
            if not keys:
                continue

            async with AsyncSession(engine) as db:
                for key in keys:
                    # Atomically get and delete the counter
                    count = await redis_client.getdel(key)
                    if not count:
                        continue

                    code = key.removeprefix("clicks:")
                    await db.execute(
                        update(URL)
                        .where(URL.code == code)
                        .values(click_count=URL.click_count + int(count))
                    )
                await db.commit()
                print(f"Flushed clicks for {len(keys)} URL(s)")
        except Exception as e:
            print(f"Click flush error: {e}")