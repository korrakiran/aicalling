"""Reserve approval before any network operation. Never retry an ambiguous dial."""

import re
import secrets

import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .config import PHONE, SID
from .db import database, row

router = APIRouter()


class ApprovedCall(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipient: str = Field(pattern="^" + PHONE + "$")
    approval_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")
    consent_verified: bool = Field(strict=True)


@router.post("/outbound")
async def outbound(
    body: ApprovedCall,
    request: Request,
    idempotency_key: str = Header(pattern=r"^[A-Za-z0-9_-]{1,100}$"),
    authorization: str = Header(""),
):
    config = request.app.state.config
    if not config.outbound:
        raise HTTPException(403, "Outbound disabled")
    if not secrets.compare_digest(
        authorization.encode(), ("Bearer " + config.key).encode()
    ):
        raise HTTPException(401)
    if not body.consent_verified or body.recipient in (config.number, config.staff):
        raise HTTPException(403)
    async with database() as conn:
        created = await row(
            conn,
            """INSERT INTO voice_outbound(request_key,recipient,approval_id)
        VALUES (%s,%s,%s) ON CONFLICT DO NOTHING RETURNING request_key""",
            idempotency_key,
            body.recipient,
            body.approval_id,
        )
        if not created:
            current = await row(
                conn,
                "SELECT * FROM voice_outbound WHERE request_key=%s",
                idempotency_key,
            )
            if (
                not current
                or current["recipient"] != body.recipient
                or current["approval_id"] != body.approval_id
            ):
                raise HTTPException(409, "Approval or key already used")
            if not current["sid"]:
                raise HTTPException(409, "Pending or uncertain. Reconcile with Twilio.")
            return {"call_sid": current["sid"]}
    try:
        result = await request.app.state.http.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{config.account}/Calls.json",
            auth=(config.account, config.token),
            data={
                "To": body.recipient,
                "From": config.number,
                "Url": config.origin + "/voice",
                "Method": "POST",
                "TimeLimit": "3600",
            },
        )
        result.raise_for_status()
        sid = result.json()["sid"]
        if not re.fullmatch(SID, sid):
            raise ValueError
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise HTTPException(502, "Dial unconfirmed. Reconcile with Twilio.") from None
    async with database() as conn:
        await conn.execute(
            "UPDATE voice_outbound SET sid=%s WHERE request_key=%s",
            (sid, idempotency_key),
        )
    return {"call_sid": sid}
