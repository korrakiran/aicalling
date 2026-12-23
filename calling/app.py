from contextlib import asynccontextmanager

import httpx
import psycopg
from fastapi import FastAPI, HTTPException

from . import outbound, relay, webhooks
from .config import settings
from .db import database


@asynccontextmanager
async def lifespan(app):
    app.state.config = settings()
    async with httpx.AsyncClient(timeout=6, trust_env=False) as client:
        app.state.http = client
        yield


app = FastAPI(title="AI Calling Agent", lifespan=lifespan, redirect_slashes=False)
for module in (webhooks, relay, outbound):
    app.include_router(module.router)


@app.get("/live")
def live():
    return {"ok": True}


@app.get("/ready")
async def ready():
    try:
        async with database() as conn:
            await conn.execute(
                "SELECT 1 FROM voice_calls,voice_slots,voice_bookings,voice_outbound LIMIT 0"
            )
    except psycopg.Error:
        raise HTTPException(503, "Database unavailable") from None
    return {"ok": True}
