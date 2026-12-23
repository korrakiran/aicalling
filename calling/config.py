import os
import re
from dataclasses import dataclass
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

PHONE = r"\+[1-9][0-9]{7,14}"
SID = r"CA[0-9a-fA-F]{32}"


@dataclass(frozen=True)
class Settings:
    origin: str
    account: str
    token: str
    number: str
    staff: str
    zone: ZoneInfo
    mode: str
    facts: str
    key: str
    outbound: bool

    @property
    def socket(self):
        return "wss://" + urlsplit(self.origin).netloc


def settings():
    env = os.environ
    if not env.get("DATABASE_URL", "").strip():
        raise ValueError("Missing DATABASE_URL")
    s = Settings(
        env["PUBLIC_URL"].rstrip("/"),
        env["TWILIO_ACCOUNT_SID"],
        env["TWILIO_AUTH_TOKEN"],
        env["TWILIO_NUMBER"],
        env["STAFF_NUMBER"],
        ZoneInfo(env.get("BUSINESS_TIMEZONE", "UTC")),
        env["MODEL_MODE"],
        env["BUSINESS_INFO"],
        env.get("OUTBOUND_KEY", ""),
        env.get("ENABLE_OUTBOUND") == "true",
    )
    url = urlsplit(s.origin)
    if not url.hostname or url.username or s.origin != "https://" + url.netloc:
        raise ValueError("PUBLIC_URL must be an HTTPS origin")
    if not re.fullmatch("AC[0-9a-fA-F]{32}", s.account) or not s.token.strip():
        raise ValueError("Invalid Twilio account settings")
    if s.number == s.staff or not all(
        re.fullmatch(PHONE, p) for p in (s.number, s.staff)
    ):
        raise ValueError("Use two different E.164 numbers")
    if s.mode not in ("local", "openai") or not 1 <= len(s.facts.strip()) <= 400:
        raise ValueError("Check MODEL_MODE and BUSINESS_INFO")
    if s.mode == "openai" and not env.get("OPENAI_API_KEY", "").strip():
        raise ValueError("Missing OpenAI key")
    if s.outbound and (len(s.key) < 24 or s.key == s.token or s.mode == "local"):
        raise ValueError("Live outbound requires OpenAI mode and a separate strong key")
    return s
