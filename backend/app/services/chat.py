"""Chat orchestration.

Given a user message on an existing conversation:
  1. Extract preferences from the message → merge into conversations.preferences.
  2. Retrieve top-k RAG chunks scoped to this tenant.
  3. Build the system prompt including the retrieved chunks.
  4. Stream the assistant reply from the LLM provider.
  5. Persist both the user and assistant messages.

The stream is exposed to callers as an async iterator of text deltas; the
endpoint layer wraps it in Server-Sent Events.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.prompts.system import VERSION as PROMPT_VERSION
from app.prompts.system import build_system_prompt
from app.services.llm import get_llm
from app.services.llm.base import ChatMessage, PreferenceExtraction, TokenUsage
from app.services.rag import RetrievedChunk, search
from app.services.recommendations import recommend
from app.services.usage import assert_can_call_llm, record_usage


def _should_recommend(prefs: PreferenceExtraction) -> bool:
    """Enough signal for room matches to be useful — budget + one directional cue."""
    if prefs.budget_max is None:
        return False
    return bool(prefs.room_type or (prefs.facilities and len(prefs.facilities) >= 1))


def _answer_sources(hits: list[RetrievedChunk]) -> list[dict[str, Any]]:
    """Summarise the property knowledge actually placed in the model prompt.

    Multiple retrieved chunks can come from the same document.  Guests need a
    readable evidence trail, not five nearly-identical filename badges, so the
    public event groups sections by document while the message record retains
    every retrieved chunk id for the operator audit trail.
    """
    sources: dict[UUID, dict[str, Any]] = {}
    for hit in hits:
        source = sources.setdefault(
            hit.document_id,
            {
                "document_id": str(hit.document_id),
                "title": hit.document_title,
                "sections": [],
            },
        )
        source["sections"].append(hit.chunk_index + 1)

    return [{**source, "sections": sorted(set(source["sections"]))} for source in sources.values()]


@dataclass
class TurnResult:
    """Streamed later; this is what the endpoint needs *before* it starts writing bytes."""

    session_id: UUID
    user_message_id: UUID
    assistant_message_id: UUID


async def _set_tenant(session: AsyncSession, tenant_id: UUID) -> None:
    await session.execute(
        text("SELECT set_config('app.current_tenant_id', :setting_value, true)"),
        {"setting_value": str(tenant_id)},
    )


async def _load_conversation(session: AsyncSession, conversation_id: UUID) -> dict[str, Any] | None:
    row = (
        (
            await session.execute(
                text(
                    "SELECT id, tenant_id, session_token, preferences, status "
                    "FROM conversations WHERE id = :id"
                ),
                {"id": str(conversation_id)},
            )
        )
        .mappings()
        .one_or_none()
    )
    return dict(row) if row else None


async def _load_history(
    session: AsyncSession, conversation_id: UUID, limit: int = 30
) -> list[ChatMessage]:
    rows = (
        (
            await session.execute(
                text(
                    "SELECT role, content FROM messages "
                    "WHERE conversation_id = :id "
                    "ORDER BY created_at DESC LIMIT :limit"
                ),
                {"id": str(conversation_id), "limit": limit},
            )
        )
        .mappings()
        .all()
    )
    return list(reversed([ChatMessage(role=r["role"], content=r["content"]) for r in rows]))


async def _tenant_name(session: AsyncSession, tenant_id: UUID) -> str:
    # tenants table has no RLS — a fresh session (no context) works here too.
    row = (
        (
            await session.execute(
                text("SELECT name FROM tenants WHERE id = :id"), {"id": str(tenant_id)}
            )
        )
        .mappings()
        .one()
    )
    return str(row["name"])


async def _persist_message(
    session: AsyncSession,
    *,
    conversation_id: UUID,
    tenant_id: UUID,
    role: str,
    content: str,
    model: str | None = None,
    retrieved_chunks: list[UUID] | None = None,
) -> UUID:
    msg_id = uuid4()
    await session.execute(
        text(
            "INSERT INTO messages "
            "(id, tenant_id, conversation_id, role, content, model, retrieved_chunks) "
            "VALUES (:id, :tid, :cid, :role, :content, :model, "
            "        CAST(:chunks AS uuid[]))"
        ),
        {
            "id": str(msg_id),
            "tid": str(tenant_id),
            "cid": str(conversation_id),
            "role": role,
            "content": content,
            "model": model,
            "chunks": (
                "{" + ",".join(str(c) for c in retrieved_chunks) + "}" if retrieved_chunks else None
            ),
        },
    )
    return msg_id


async def _update_preferences(
    session: AsyncSession, conversation_id: UUID, prefs: PreferenceExtraction
) -> None:
    await session.execute(
        text("UPDATE conversations SET preferences = CAST(:p AS jsonb) WHERE id = :id"),
        {"p": prefs.model_dump_json(), "id": str(conversation_id)},
    )


async def handle_user_turn(
    *,
    conversation_id: UUID,
    tenant_id: UUID,
    user_content: str,
) -> AsyncIterator[dict[str, Any]]:
    """Yield SSE-shaped events for a single user turn.

    Events emitted (as dicts — endpoint layer serialises):
      * ``{"type": "user_message", "id": ...}``
      * ``{"type": "preferences", "preferences": {...}}``
      * ``{"type": "delta", "text": "..."}``  (may repeat many times)
      * ``{"type": "assistant_message", "id": ..., "content": "..."}``
      * ``{"type": "sources", "sources": [...]}`` (when property knowledge was used)
      * ``{"type": "done"}``
    """
    llm = get_llm()

    # Gate the whole turn up front. Checking once per turn rather than once per
    # call keeps a single reply from being cut in half, and the overshoot is
    # bounded by max_tokens.
    await assert_can_call_llm(tenant_id)

    # Providers report usage as they finish; recorded after the reply is sent so
    # accounting never delays or breaks the stream.
    spent: list[TokenUsage] = []
    record = spent.append

    async with AsyncSessionLocal() as base:
        await _set_tenant(base, tenant_id)
        conv = await _load_conversation(base, conversation_id)
        if conv is None:
            raise ValueError("conversation not found")
        tenant_name = await _tenant_name(base, tenant_id)

    prefs = PreferenceExtraction(**(conv["preferences"] or {}))

    # ─── 1. Extract preferences + persist the user message. ──────────────────
    prefs_updated = await llm.extract_preferences(user_content, prefs, on_usage=record)
    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        user_msg_id = await _persist_message(
            session,
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            role="user",
            content=user_content,
        )
        await _update_preferences(session, conversation_id, prefs_updated)
        await session.commit()

    yield {"type": "user_message", "id": str(user_msg_id)}
    yield {"type": "preferences", "preferences": prefs_updated.model_dump()}

    # ─── 1b. If preferences are complete enough, surface room matches. ───────
    if _should_recommend(prefs_updated):
        async with AsyncSessionLocal() as session:
            await _set_tenant(session, tenant_id)
            recs = await recommend(
                session,
                tenant_id=tenant_id,
                prefs=prefs_updated.model_dump(),
                limit=3,
                conversation_id=conversation_id,
            )
            await session.commit()
        if recs:
            yield {
                "type": "recommendations",
                "rooms": [
                    {
                        "room_id": str(r.room_id),
                        "room_name": r.room_name,
                        "property_id": str(r.property_id),
                        "property_name": r.property_name,
                        "price_amount": r.price_amount,
                        "price_currency": r.price_currency,
                        "price_period": r.price_period,
                        "hero_image_url": r.hero_image_url,
                        "top_facility_labels": r.top_facility_labels,
                        "breakdown": r.breakdown.to_dict(),
                        "assessed_factors": r.assessed_factors,
                        "reasoning": r.reasoning,
                    }
                    for r in recs
                ],
            }

    # ─── 2. RAG retrieval for grounding. ─────────────────────────────────────
    retrieved_ids: list[UUID] = []
    retrieved_texts: list[str] = []
    answer_sources: list[dict[str, Any]] = []
    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        hits = await search(session, query=user_content, limit=5)
        for h in hits:
            retrieved_ids.append(h.chunk_id)
            retrieved_texts.append(h.content)
        answer_sources = _answer_sources(hits)

    # ─── 3. Build system prompt + stream assistant reply. ────────────────────
    system = build_system_prompt(
        tenant_name=tenant_name,
        prefs=prefs_updated,
        retrieved_chunks=retrieved_texts,
    )
    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        history = await _load_history(session, conversation_id)

    parts: list[str] = []
    async for delta in llm.stream_chat(system=system, messages=history, on_usage=record):
        parts.append(delta)
        yield {"type": "delta", "text": delta}

    assistant_content = "".join(parts).strip() or "…"

    # ─── 4. Persist assistant message. ───────────────────────────────────────
    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        assistant_msg_id = await _persist_message(
            session,
            conversation_id=conversation_id,
            tenant_id=tenant_id,
            role="assistant",
            content=assistant_content,
            model=llm.name,
            retrieved_chunks=retrieved_ids,
        )
        # Store both the prompt version and guest-visible evidence summary so
        # operators can audit what supported an answer after the live stream.
        await session.execute(
            text("UPDATE messages SET tool_calls = CAST(:m AS jsonb) WHERE id = :id"),
            {
                "m": json.dumps(
                    {
                        "prompt_version": PROMPT_VERSION,
                        "answer_sources": answer_sources,
                    }
                ),
                "id": str(assistant_msg_id),
            },
        )
        await session.commit()

    yield {
        "type": "assistant_message",
        "id": str(assistant_msg_id),
        "content": assistant_content,
    }
    if answer_sources:
        yield {"type": "sources", "sources": answer_sources}

    # Account for the turn once the guest has their reply. Doing it here rather
    # than per call means a caller who disconnects mid-stream still gets billed
    # for what was generated, and record_usage swallows its own failures so
    # accounting cannot break a completed turn.
    for usage in spent:
        await record_usage(tenant_id, usage)

    yield {"type": "done"}


async def create_conversation(*, tenant_slug: str, channel: str = "web") -> tuple[UUID, str]:
    """Look up tenant by slug, create a new conversation, return (id, session_token)."""
    async with AsyncSessionLocal() as session:
        row = (
            (
                await session.execute(
                    text("SELECT id, name FROM tenants WHERE slug = :s AND deleted_at IS NULL"),
                    {"s": tenant_slug},
                )
            )
            .mappings()
            .one_or_none()
        )
    if row is None:
        raise ValueError("tenant not found")

    tenant_id = row["id"]
    token = uuid4().hex + uuid4().hex  # 64 hex chars
    conv_id = uuid4()

    async with AsyncSessionLocal() as session:
        await _set_tenant(session, tenant_id)
        await session.execute(
            text(
                "INSERT INTO conversations (id, tenant_id, session_token, channel, status, preferences) "
                "VALUES (:id, :tid, :tok, :ch, 'active', CAST('{}' AS jsonb))"
            ),
            {"id": str(conv_id), "tid": str(tenant_id), "tok": token, "ch": channel},
        )
        await session.commit()

    return conv_id, token


async def resolve_session(session_token: str) -> tuple[UUID, UUID] | None:
    """Given a session token, return (conversation_id, tenant_id) or None.

    Uses the ``session_token_lookup`` RLS policy (migration 0003) to permit a
    single-row SELECT before we know which tenant to scope to.
    """
    async with AsyncSessionLocal() as session:
        await session.execute(
            text("SELECT set_config('app.chat_session_token', :setting_value, true)"),
            {"setting_value": str(session_token)},
        )
        row = (
            (
                await session.execute(
                    text(
                        "SELECT id, tenant_id FROM conversations "
                        "WHERE session_token = :t "
                        "  AND status IN ('active', 'needs_attention')"
                    ),
                    {"t": session_token},
                )
            )
            .mappings()
            .one_or_none()
        )
    if row is None:
        return None
    return row["id"], row["tenant_id"]
