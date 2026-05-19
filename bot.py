import logging
import re

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request, Response

import claude_runner
import config
import matchup_client
import meta_client
import state

logging.basicConfig(
    level=config.LOG_LEVEL,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
log = logging.getLogger("bot")

app = FastAPI()
state.init_db()


@app.get("/health")
async def health() -> dict:
    return {"ok": True}


@app.get("/webhook")
async def verify(request: Request) -> Response:
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")
    if mode == "subscribe" and token == config.META_VERIFY_TOKEN:
        return Response(content=challenge or "", media_type="text/plain")
    raise HTTPException(status_code=403, detail="verification failed")


@app.post("/webhook")
async def inbound(
    request: Request,
    background: BackgroundTasks,
    x_hub_signature_256: str | None = Header(default=None),
) -> dict:
    raw = await request.body()
    if not meta_client.verify_signature(raw, x_hub_signature_256):
        log.warning("signature verification failed")
        raise HTTPException(status_code=403, detail="bad signature")

    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="bad json")

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []) or []:
                if msg.get("type") != "text":
                    continue
                background.add_task(_handle_text_message, msg, value)

    return {"ok": True}


async def _handle_text_message(msg: dict, value: dict) -> None:
    message_id = msg.get("id")
    phone = msg.get("from")
    body = (msg.get("text") or {}).get("body", "").strip()
    if not (message_id and phone and body):
        return
    if state.already_seen(message_id):
        log.info("dup message %s — skip", message_id)
        return

    contacts = value.get("contacts") or []
    wa_name = (contacts[0].get("profile", {}).get("name") if contacts else None) or None

    state.record_message(phone, "user", body)
    log.info("inbound from=%s name=%s body=%r", phone, wa_name, body)

    try:
        reply = await _route(phone, wa_name, body)
    except Exception as e:
        log.exception("router crashed")
        reply = "Sorry, something went wrong on my side. Try again?"

    state.record_message(phone, "assistant", reply)
    try:
        await meta_client.send_text(phone, reply)
    except Exception:
        log.exception("send_text failed")


JOIN_RE = re.compile(r"^\s*JOIN\b\s*(?P<ref>\S+)?", re.IGNORECASE)


async def _route(phone: str, wa_name: str | None, body: str) -> str:
    join = JOIN_RE.match(body)
    if join:
        return await _handle_join(phone, wa_name, join.group("ref"))

    player = state.get_player(phone) or {}
    history = state.recent_history(phone, limit=10)[:-1]  # exclude the just-recorded msg
    return await claude_runner.reply(history, player, body)


async def _handle_join(phone: str, wa_name: str | None, referrer: str | None) -> str:
    recipient_label = f"WhatsApp:{phone}" + (f" (ref:{referrer})" if referrer else "")
    try:
        code_obj = await matchup_client.generate_invite_code(recipient_label)
    except Exception:
        log.exception("invite code generation failed")
        return (
            "I couldn't pull a code right now — something on our side. "
            "Mind trying again in a minute?"
        )

    code = code_obj.get("code") or code_obj.get("inviteCode")
    redeem_url = (
        code_obj.get("redeemUrl")
        or (config.MATCHUP_UNIVERSAL_URL + code if code and config.MATCHUP_UNIVERSAL_URL else None)
    )

    state.upsert_player(phone, None, wa_name, code)

    name_bit = f" {wa_name}" if wa_name else ""
    lines = [
        f"Welcome to MatchUp{name_bit} 🏓",
        f"Your invite code: *{code}*",
    ]
    if redeem_url:
        lines.append(f"Tap to open the app: {redeem_url}")
    else:
        if config.MATCHUP_IOS_URL:
            lines.append(f"iPhone: {config.MATCHUP_IOS_URL}")
        if config.MATCHUP_ANDROID_URL:
            lines.append(f"Android: {config.MATCHUP_ANDROID_URL}")
        lines.append("Open the app → Sign up → paste the code on the invite screen.")
    return "\n".join(lines)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("bot:app", host="0.0.0.0", port=config.PORT, log_level=config.LOG_LEVEL.lower())
