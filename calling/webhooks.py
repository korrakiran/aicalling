import json
import re
from urllib.parse import parse_qsl
from xml.etree import ElementTree as ET

import psycopg
from fastapi import APIRouter, HTTPException, Request, Response
from twilio.request_validator import RequestValidator

from .config import SID
from .db import database, register, row

router = APIRouter()


async def signed(request):
    cfg = request.app.state.config
    raw = await request.body()
    if len(raw) > 32768 or request.url.query:
        raise HTTPException(400)
    pairs = parse_qsl(raw.decode("utf8", errors="replace"), keep_blank_values=True)
    form = dict(pairs)
    signature = request.headers.get("x-twilio-signature", "")
    if (
        len(form) != len(pairs)
        or not signature
        or not RequestValidator(cfg.token).validate(
            cfg.origin + request.url.path, form, signature
        )
    ):
        raise HTTPException(403)
    if form.get("AccountSid") != cfg.account or not re.fullmatch(
        SID, form.get("CallSid", "")
    ):
        raise HTTPException(403)
    return cfg, form


def xml(root):
    return Response(ET.tostring(root, encoding="utf-8"), media_type="application/xml")


@router.post("/voice")
async def voice(request: Request):
    cfg, form = await signed(request)
    if form.get("To") != cfg.number and form.get("From") != cfg.number:
        raise HTTPException(403)
    call = await register(form["CallSid"])
    root = ET.Element("Response")
    if call["ended"]:
        ET.SubElement(root, "Hangup")
    else:
        connect = ET.SubElement(
            root, "Connect", action=cfg.origin + "/action", method="POST"
        )
        ET.SubElement(
            connect,
            "ConversationRelay",
            url=f"{cfg.socket}/relay/{call['relay_id']}",
            welcomeGreeting="Hello, I am an AI assistant. I can help with appointments or connect you to staff. How can I help?",
            interruptible="speech",
        )
    return xml(root)


@router.post("/action")
async def action(request: Request):
    cfg, form = await signed(request)
    try:
        async with database() as conn:
            call = await row(
                conn,
                "UPDATE voice_calls SET ended=true,pending=NULL WHERE sid=%s AND NOT ended RETURNING sid",
                form["CallSid"],
            )
    except psycopg.Error:
        # A signed transfer must still reach staff during a booking DB outage.
        call = cfg.number in (form.get("From"), form.get("To"))
    root = ET.Element("Response")
    try:
        reason = json.loads(form.get("HandoffData", "{}")).get("reason")
    except (ValueError, AttributeError):
        reason = None
    if call and (
        reason in ("staff", "timeout", "technical", "no_availability")
        or form.get("SessionStatus") == "failed"
    ):
        ET.SubElement(root, "Say").text = "I will connect you with a staff member."
        ET.SubElement(root, "Dial", timeout="25").text = cfg.staff
    else:
        ET.SubElement(root, "Hangup")
    return xml(root)
