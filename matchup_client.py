import asyncio
import logging

import httpx

import config

log = logging.getLogger(__name__)

LOGIN_PATH = "/api/v2/organizer/auth/login"
INVITE_CODES_PATH = "/api/v1/admin/invite-codes"

_session_lock = asyncio.Lock()
_client: httpx.AsyncClient | None = None


async def _get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(
            base_url=config.MATCHUP_BASE_URL,
            timeout=20,
            headers={"User-Agent": "matchup-wa-bot/0.1"},
        )
    return _client


async def _login() -> None:
    client = await _get_client()
    payload = {
        "email": config.MATCHUP_ADMIN_EMAIL,
        "password": config.MATCHUP_ADMIN_PASSWORD,
        "deviceLabel": "matchup-wa-bot",
    }
    r = await client.post(LOGIN_PATH, json=payload)
    if r.status_code >= 300:
        log.error("matchup login failed: %s %s", r.status_code, r.text)
        r.raise_for_status()
    log.info("matchup login ok; cookies=%s", list(client.cookies.keys()))


async def _post_json(path: str, payload: dict) -> httpx.Response:
    client = await _get_client()
    async with _session_lock:
        if "mu_v2_access" not in client.cookies:
            await _login()
    r = await client.post(path, json=payload)
    if r.status_code == 401:
        async with _session_lock:
            await _login()
        r = await client.post(path, json=payload)
    return r


async def generate_invite_code(recipient_label: str, intended_tier: str = "Premium") -> dict:
    payload = {
        "recipientLabel": recipient_label,
        "intendedTier": intended_tier,
        "expiresAt": None,
    }
    r = await _post_json(INVITE_CODES_PATH, payload)
    if r.status_code >= 300:
        log.error("invite-code gen failed: %s %s", r.status_code, r.text)
        raise RuntimeError(f"MatchUp returned {r.status_code}")
    return r.json()
