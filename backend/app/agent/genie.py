import asyncio
import json
import logging
import re

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.agent.prompts import build_system_prompt
from app.core.config import settings

log = logging.getLogger("genie")

MAX_STEPS = 8
MAX_HISTORY = 60
AFFIRM = re.compile(r"\b(yes|yeah|yep|yup|sure|ok|okay|confirm|confirmed|go ahead|place it|place the order|do it|"
                    r"proceed|haan|han|theek hai|approved?)\b", re.I)

_client = None
_decls = None


def _gemini():
    global _client
    if _client is None:
        _client = genai.Client(api_key=settings.GEMINI_API_KEY)
    return _client


def _simplify(s):
    """Turn pydantic's JSON schema into the simpler shape Gemini accepts (no anyOf-null, titles, defaults)."""
    if isinstance(s, dict):
        if "anyOf" in s:
            options = [o for o in s["anyOf"] if o.get("type") != "null"]
            base = _simplify(options[0]) if options else {"type": "string"}
            if "description" in s:
                base["description"] = s["description"]
            return base
        return {k: _simplify(v) for k, v in s.items() if k not in ("title", "default")}
    if isinstance(s, list):
        return [_simplify(x) for x in s]
    return s


async def _mcp(token: str, fn):
    async with streamablehttp_client(settings.MCP_URL, headers={"Authorization": f"Bearer {token}"}) as (r, w, _):
        async with ClientSession(r, w) as session:
            await session.initialize()
            return await fn(session)


async def _declarations(token: str):
    global _decls
    if _decls is None:
        tools = await _mcp(token, lambda s: s.list_tools())
        _decls = [types.FunctionDeclaration(name=t.name, description=t.description or "",
                                            parameters_json_schema=_simplify(t.inputSchema))
                  for t in tools.tools]
    return _decls


async def _call_tool(token: str, name: str, args: dict):
    async def go(session):
        r = await session.call_tool(name, args)
        return r.isError, (r.content[0].text if r.content else "")

    try:
        is_err, text = await _mcp(token, go)
    except Exception:
        log.exception("MCP call failed")
        return False, {"error": "The ordering service is temporarily unavailable."}
    if is_err:
        return False, {"error": text}
    try:
        return True, json.loads(text)
    except ValueError:
        return True, {"text": text}


def _guard(conv, name: str, args: dict):
    """Human-in-the-loop enforced in code. Returns a message if the call must be blocked."""
    if name != "place_order":
        return None
    conf = str(args.get("confirmation_id", ""))
    shown = conv.previews.get(conf)
    if shown is None:
        return ("BLOCKED: no preview with this confirmation_id exists in this conversation. "
                "Call preview_order, show it to the user and ask for confirmation.")
    if shown >= conv.turn:
        return ("BLOCKED: the user has not seen this preview yet. Present it, ask 'Shall I place this order?' "
                "and wait for their next message.")
    if not AFFIRM.search(conv.latest_user or ""):
        return ("BLOCKED: the user's latest message is not an explicit yes. Ask them to reply 'yes' to confirm, "
                "or handle what they actually asked.")
    return None


async def _stream(contents, cfg):
    delay, yielded = 2, False
    for attempt in range(4):
        try:
            stream = await _gemini().aio.models.generate_content_stream(
                model=settings.GEMINI_MODEL, contents=contents, config=cfg)
            async for chunk in stream:
                yielded = True
                yield chunk
            return
        except genai_errors.APIError as e:
            if not yielded and e.code in (429, 500, 503) and attempt < 3:
                await asyncio.sleep(delay)
                delay *= 2
                continue
            raise


async def run_turn(token: str, profile: dict, conv, user_message: str):
    """One user message -> a stream of events (dicts)."""
    conv.turn += 1
    conv.latest_user = user_message
    conv.history.append(types.Content(role="user", parts=[types.Part(text=user_message)]))
    if len(conv.history) > MAX_HISTORY:
        conv.history = conv.history[-MAX_HISTORY:]
        while conv.history and not (conv.history[0].role == "user" and conv.history[0].parts
                                    and conv.history[0].parts[0].text):
            conv.history.pop(0)                     # never start mid tool-call

    cfg = types.GenerateContentConfig(
        system_instruction=build_system_prompt(profile),
        tools=[types.Tool(function_declarations=await _declarations(token))],
        temperature=0.2,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )
    usage = {"input_tokens": 0, "output_tokens": 0, "tool_calls": 0, "model_calls": 0}

    for _ in range(MAX_STEPS):
        parts, calls = [], []
        step_in = step_out = 0
        async for chunk in _stream(conv.history, cfg):
            um = chunk.usage_metadata
            if um:
                step_in = um.prompt_token_count or step_in
                step_out = um.candidates_token_count or step_out
            if not chunk.candidates:
                continue
            content = chunk.candidates[0].content
            if not content or not content.parts:
                continue
            for p in content.parts:
                parts.append(p)
                if p.function_call:
                    calls.append(p.function_call)
                elif p.text and not getattr(p, "thought", False):
                    yield {"type": "text", "delta": p.text}
        usage["input_tokens"] += step_in
        usage["output_tokens"] += step_out
        usage["model_calls"] += 1

        if not parts:
            yield {"type": "text", "delta": "Sorry, I could not produce an answer. Please try again."}
            break
        conv.history.append(types.Content(role="model", parts=parts))
        if not calls:
            break

        responses = []
        for fc in calls:
            args = dict(fc.args or {})
            yield {"type": "tool_call", "name": fc.name, "args": args}
            blocked = _guard(conv, fc.name, args)
            ok, data = (False, {"error": blocked}) if blocked else await _call_tool(token, fc.name, args)
            usage["tool_calls"] += 1
            if ok and fc.name == "preview_order" and isinstance(data, dict) and "confirmation_id" in data:
                conv.previews.setdefault(data["confirmation_id"], conv.turn)
            yield {"type": "tool_result", "name": fc.name, "ok": ok, "result": data}
            if ok and isinstance(data, dict):
                if "cart_id" in data and "items" in data:
                    yield {"type": "cart", "cart": data}
                if "order_id" in data:
                    yield {"type": "order", "order": data}
            responses.append(types.Part.from_function_response(
                name=fc.name, response={"result": data} if ok else {"error": data["error"]}))
        conv.history.append(types.Content(role="user", parts=responses))
    else:
        yield {"type": "text", "delta": "\n(I stopped because this took too many steps. Tell me what to do next.)"}

    yield {"type": "done", "usage": usage}