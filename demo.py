"""Signed, loopback-only ConversationRelay simulator. Makes no phone calls."""

import asyncio
import json
import uuid
from xml.etree import ElementTree as ET

import httpx
from twilio.request_validator import RequestValidator
from websockets.asyncio.client import connect


async def main():
    sid = "CA" + uuid.uuid4().hex
    account = "AC" + "0" * 32
    form = {"AccountSid": account, "CallSid": sid, "To": "+12025550101"}
    validator = RequestValidator("demo-token")

    def headers(url, params):
        return {"X-Twilio-Signature": validator.compute_signature(url, params)}

    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8011", trust_env=False
    ) as api:
        voice = await api.post(
            "/voice", data=form, headers=headers("https://demo.invalid/voice", form)
        )
        url = (
            ET.fromstring(voice.raise_for_status().content)
            .find("Connect/ConversationRelay")
            .attrib["url"]
        )
        async with connect(
            url.replace("wss://demo.invalid", "ws://127.0.0.1:8011"),
            additional_headers=headers(url, {}),
            proxy=None,
        ) as ws:
            await ws.send(
                json.dumps(
                    {
                        "type": "setup",
                        "accountSid": account,
                        "callSid": sid,
                        "sessionId": "demo",
                    }
                )
            )
            for text, expected in [
                ("Book an appointment", "Option 1"),
                ("one", "yes or no"),
                ("yes", "confirmed"),
                ("staff", "staff"),
            ]:
                await ws.send(
                    json.dumps({"type": "prompt", "voicePrompt": text, "last": True})
                )
                reply = json.loads(await asyncio.wait_for(ws.recv(), 12))
                print(text, "→", reply.get("token", reply.get("handoffData")))
                assert expected in reply.get("token", reply.get("handoffData", ""))
        form["HandoffData"] = reply["handoffData"]
        action = await api.post(
            "/action", data=form, headers=headers("https://demo.invalid/action", form)
        )
        assert (
            ET.fromstring(action.raise_for_status().content).findtext("Dial")
            == "+12025550102"
        )


if __name__ == "__main__":
    asyncio.run(main())
