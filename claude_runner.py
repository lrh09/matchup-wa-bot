import asyncio
import json
import logging

import config

log = logging.getLogger(__name__)


SYSTEM_PROMPT = """\
You are the MatchUp WhatsApp assistant. MatchUp is a Malaysian table tennis (and \
other racket sports) community platform — players track their rating, find matches, \
and join tournaments.

You help players over WhatsApp. You are warm, brief, and human. Speak natural English; \
mirror Manglish / Bahasa / Mandarin / Tamil only if the user uses it first. WhatsApp \
replies must be SHORT — 1–3 sentences max. No bullet lists unless really needed.

You will be given:
- The user's recent conversation with you (last few turns)
- The user's name and player record if they're already signed up (else "unknown")
- Their latest message

Reply with the message body only — no preamble, no JSON, no quotes around the text. \
Just the message you want sent on WhatsApp.

Hard rules:
- Never fabricate an invite code, app link, rank, or player info. If you don't have \
  the data, ask the user to text JOIN to start onboarding, or say you'll check.
- If the user asks how to sign up, tell them to text JOIN.
- If the user is hostile or off-topic, decline politely and steer back to MatchUp.
"""


async def reply(history: list[dict], player_ctx: dict | None, user_msg: str) -> str:
    history_lines = "\n".join(
        f"{h['role'].upper()}: {h['body']}" for h in history[-10:]
    )
    ctx_str = (
        f"Player: {player_ctx.get('display_name', 'unknown')} "
        f"(player_id={player_ctx.get('player_id')})"
        if player_ctx and player_ctx.get("player_id")
        else "Player: unknown (not signed up yet)"
    )
    prompt = (
        f"{SYSTEM_PROMPT}\n\n"
        f"--- CONTEXT ---\n{ctx_str}\n\n"
        f"--- HISTORY ---\n{history_lines or '(no prior messages)'}\n\n"
        f"--- NEW MESSAGE FROM USER ---\n{user_msg}\n\n"
        f"--- YOUR REPLY ---"
    )

    proc = await asyncio.create_subprocess_exec(
        config.CLAUDE_BIN,
        "-p",
        prompt,
        "--output-format",
        "json",
        "--model",
        config.CLAUDE_MODEL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)
    except asyncio.TimeoutError:
        proc.kill()
        log.error("claude -p timed out")
        return "Sorry, I'm a bit slow right now — try again in a moment?"

    if proc.returncode != 0:
        log.error("claude -p failed: %s", stderr.decode(errors="replace"))
        return "Sorry, I hit an error. Try again?"

    try:
        parsed = json.loads(stdout.decode())
        result = parsed.get("result") or parsed.get("response") or ""
        return result.strip() or "Sorry, didn't catch that — say again?"
    except json.JSONDecodeError:
        return stdout.decode(errors="replace").strip() or "Sorry, try again?"
