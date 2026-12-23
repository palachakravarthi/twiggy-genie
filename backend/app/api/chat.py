import json
import logging
import uuid

from fastapi import APIRouter, Depends, Header
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agent.conversation import get_conversation
from app.agent.genie import run_turn
from app.core.config import settings
from app.core.database import engine
from app.core.dependencies import get_user_id, load_profile
from app.core.exceptions import AppError
from app.agent.language import reply_language

log = logging.getLogger("chat")
router = APIRouter(prefix="/api")


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = Field(default=None, max_length=64)


def _profile(uid: str) -> dict:
    with engine.begin() as conn:              # short transaction: not held open while streaming
        return load_profile(conn, uid)

@router.post("/chat")
async def chat(body: ChatIn, authorization: str = Header(...), uid: str = Depends(get_user_id)):
    if not settings.GEMINI_API_KEY:
        raise AppError(503, "agent_unavailable", "The agent is not configured")
    token = authorization[7:].strip()
    profile = await run_in_threadpool(_profile, uid)
    profile = {**profile, "reply_language": reply_language(body.message)}
    cid = body.conversation_id or uuid.uuid4().hex
    conv = get_conversation(uid, cid)

    async def events():
        yield f"data: {json.dumps({'type': 'start', 'conversation_id': cid})}\n\n"
        try:
            async for ev in run_turn(token, profile, conv, body.message):
                yield f"data: {json.dumps(ev, default=str)}\n\n"
        except Exception:
            log.exception("chat turn failed")
            yield f"data: {json.dumps({'type': 'error', 'message': 'Something went wrong. Please try again.'})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})