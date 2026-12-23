import asyncio
import json
import logging
from uuid import UUID, uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from twilio.request_validator import RequestValidator

from . import db
from .workflow import handle

router = APIRouter()
logger = logging.getLogger(__name__)


async def receive(ws):
    data = await asyncio.wait_for(ws.receive_text(), 45)
    if len(data) > 16384:
        raise ValueError("Frame too large")
    message = json.loads(data)
    if not isinstance(message, dict):
        raise TypeError("Invalid frame")
    return message


@router.websocket("/relay/{relay_id}")
async def relay(ws: WebSocket, relay_id: UUID):
    cfg = ws.app.state.config
    signature = ws.headers.get("x-twilio-signature", "")
    validator = RequestValidator(cfg.token)
    if (
        ws.url.query
        or not signature
        or not any(
            validator.validate(origin + ws.url.path + suffix, {}, signature)
            for origin in (cfg.socket, cfg.origin)
            for suffix in ("", "/")
        )
    ):
        await ws.close(code=1008)
        return
    await ws.accept()
    reason = "technical"
    try:
        first = await asyncio.wait_for(receive(ws), 8)
        sid = first.get("callSid")
        session = uuid4().hex
        if (
            first.get("type") != "setup"
            or first.get("accountSid") != cfg.account
            or not isinstance(sid, str)
            or not await db.attach(sid, relay_id, session)
        ):
            await ws.close(code=1008)
            return
        while True:
            message = await receive(ws)
            kind = message.get("type")
            if kind == "interrupt":
                await db.interrupt(sid, session)
                continue
            if kind == "error":
                break
            if kind != "prompt" or message.get("last") is not True:
                continue
            text = message["voicePrompt"]
            if not isinstance(text, str) or not 0 < len(text.strip()) <= 1000:
                break
            async with asyncio.timeout(10):
                result = await handle(cfg, ws.app.state.http, sid, session, text)
            if "end" in result:
                reason = result["end"]
                if reason == "stale":
                    await ws.close()
                    return
                break
            await ws.send_json(
                {
                    "type": "text",
                    "token": result["reply"],
                    "last": True,
                    "interruptible": True,
                }
            )
    except WebSocketDisconnect:
        return
    except TimeoutError:
        reason = "timeout"
    except Exception as exc:  # noqa: BLE001
        logger.warning("Transfer after %s", type(exc).__name__)
    await ws.send_json({"type": "end", "handoffData": json.dumps({"reason": reason})})
