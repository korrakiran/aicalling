"""The database is authoritative. A call can make at most one booking."""

from .db import row


async def available(conn):
    results = await conn.execute("""SELECT starts_at FROM voice_slots s WHERE starts_at>clock_timestamp()
      AND NOT EXISTS (SELECT 1 FROM voice_bookings b WHERE s.starts_at=b.starts_at)
      ORDER BY starts_at LIMIT 3""")
    return [item["starts_at"] async for item in results]


async def claim(conn, sid, slot):
    await conn.execute(
        """INSERT INTO voice_bookings(request_key,starts_at)
    SELECT %s,starts_at FROM voice_slots WHERE starts_at=%s AND starts_at>clock_timestamp()
    ON CONFLICT DO NOTHING""",
        (sid, slot),
    )
    return await existing(conn, sid)


async def existing(conn, sid):
    return await row(
        conn, "SELECT reference,starts_at FROM voice_bookings WHERE request_key=%s", sid
    )


def describe(slot, zone):
    return slot.astimezone(zone).strftime("%A %B %d, %Y at %I:%M %p %Z")
