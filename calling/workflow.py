"""A fresh graph invocation handles one final caller utterance."""

from dataclasses import dataclass
from typing import TypedDict

import httpx
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from psycopg import AsyncConnection

from . import booking, planner
from .config import Settings
from .db import active, database


@dataclass
class Context:
    config: Settings
    client: httpx.AsyncClient
    conn: AsyncConnection
    call: dict


class Turn(TypedDict, total=False):
    text: str
    route: str
    index: int
    reply: str
    end: str


async def decide(state: Turn, runtime: Runtime[Context]):
    ctx = runtime.context
    text = planner.normalize(state["text"])
    if ctx.call["turns"] >= 30:
        return {"route": "staff"}
    if ctx.call["pending"] and text in {
        "yes",
        "yes please",
        "confirm",
        "i confirm",
        "yes, confirm",
    }:
        return {"route": "book"}
    if text in {"no", "no thanks", "no thank you"}:
        return {"route": "decline"}
    index = planner.choice(text)
    if index is not None:
        return {"route": "select", "index": index}
    return {"route": await planner.classify(ctx.client, ctx.config, state["text"])}


async def options(ctx, prefix=""):
    slots = await booking.available(ctx.conn)
    await ctx.conn.execute(
        "UPDATE voice_calls SET offered=%s WHERE sid=%s", (slots, ctx.call["sid"])
    )
    if not slots:
        return {"end": "no_availability"}
    items = [
        f"Option {n}, {booking.describe(slot, ctx.config.zone)}."
        for n, slot in enumerate(slots, 1)
    ]
    return {"reply": prefix + " ".join(items) + " Which option number would you like?"}


def confirmation(ctx, reservation):
    when = booking.describe(reservation["starts_at"], ctx.config.zone)
    return {
        "reply": f"Your appointment is confirmed for {when}. Your reference is {reservation['reference']}."
    }


async def schedule(state: Turn, runtime: Runtime[Context]):
    ctx = runtime.context
    call = ctx.call
    previous = await booking.existing(ctx.conn, call["sid"])
    if previous:
        return confirmation(ctx, previous)
    if state["route"] == "book":
        result = await booking.claim(ctx.conn, call["sid"], call["pending"])
        if result:
            return confirmation(ctx, result)
        return await options(ctx, "That time is no longer available. ")
    if state["route"] == "select" and state["index"] < len(call["offered"]):
        slot = call["offered"][state["index"]]
        await ctx.conn.execute(
            "UPDATE voice_calls SET pending=%s WHERE sid=%s", (slot, call["sid"])
        )
        return {
            "reply": f"Book {booking.describe(slot, ctx.config.zone)}? Please say yes or no."
        }
    return await options(ctx)


async def speak(state: Turn, runtime: Runtime[Context]):
    route = state["route"]
    if route in ("staff", "goodbye"):
        return {"end": route}
    return {
        "reply": {
            "decline": "I have not made a new booking. What else can I help with?",
            "information": runtime.context.config.facts,
            "clarify": "Please ask for appointment times, business information, or a staff member.",
        }[route]
    }


def build():
    graph = StateGraph(Turn, context_schema=Context)
    for node in (decide, schedule, speak):
        graph.add_node(node)
    graph.add_edge(START, "decide")
    graph.add_conditional_edges(
        "decide",
        lambda state: state["route"] in ("book", "availability", "select"),
        {True: "schedule", False: "speak"},
    )
    graph.add_edge("schedule", END)
    graph.add_edge("speak", END)
    return graph.compile()


graph = build()


async def handle(config, client, sid, session, text):
    async with database() as conn:
        call = await active(conn, sid, session)
        if not call:
            return {"end": "stale"}
        # Any response consumes the pending question. Only a new selection can arm it.
        await conn.execute(
            "UPDATE voice_calls SET pending=NULL,turns=turns+1 WHERE sid=%s", (sid,)
        )
        state = await graph.ainvoke(
            {"text": text}, context=Context(config, client, conn, call)
        )
    # Exiting the context commits before ConversationRelay receives a confirmation.
    return state
