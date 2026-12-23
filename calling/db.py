import os
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row


@asynccontextmanager
async def database():
    async with await psycopg.AsyncConnection.connect(
        os.environ["DATABASE_URL"], connect_timeout=4, row_factory=dict_row
    ) as conn:
        await conn.execute("SET LOCAL statement_timeout = '4s'")
        yield conn


async def row(conn, sql, *args):
    return await (await conn.execute(sql, args)).fetchone()


async def register(sid):
    async with database() as conn:
        return await row(
            conn,
            """INSERT INTO voice_calls(sid,relay_id) VALUES (%s,%s)
        ON CONFLICT(sid) DO UPDATE SET sid=excluded.sid
        RETURNING relay_id,ended""",
            sid,
            uuid4(),
        )


async def attach(sid, relay, session):
    async with database() as conn:
        return await row(
            conn,
            """UPDATE voice_calls SET session_id=%s,pending=NULL
        WHERE sid=%s AND relay_id=%s AND NOT ended AND created_at>now()-interval '1 hour'
        RETURNING sid""",
            session,
            sid,
            relay,
        )


async def interrupt(sid, session):
    async with database() as conn:
        await conn.execute(
            "UPDATE voice_calls SET pending=NULL WHERE sid=%s AND session_id=%s",
            (sid, session),
        )


async def active(conn, sid, session):
    return await row(
        conn,
        """SELECT * FROM voice_calls WHERE sid=%s AND session_id=%s
    AND NOT ended AND created_at>now()-interval '1 hour' FOR UPDATE""",
        sid,
        session,
    )


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute(Path(__file__).with_name("schema.sql").read_text())
