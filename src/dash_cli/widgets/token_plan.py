"""Token Plan credits widget (Aliyun Bailian Token Plan).

Aliyun exposes no public quota API for Token Plan keys. This widget reads the
Bailian console's internal usage API using the user's Aliyun session cookies
(one-time setup, see README "Token Plan"). The contract was verified live:

    POST https://bailian-cs.console.aliyun.com/data/api.json
         ?action=BroadScopeAspnGateway&product=sfm_bailian&api=<USAGE_API>
    form: params=<envelope JSON>&sec_token=<token>&region=cn-beijing

sec_token comes from GET /tool/user/info.json (cookie-only), which also
reports the session expiry timestamp. Sessions last ~48h with keep-login.
"""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from rich.markup import escape
from textual import work
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static

CONSOLE_URL = (
    "https://bailian.console.aliyun.com/cn-beijing/subscription/token-plan/personal"
)
INFO_URL = "https://bailian.console.aliyun.com/tool/user/info.json"
API_URL = "https://bailian-cs.console.aliyun.com/data/api.json"
USAGE_API = "zeldaHttp.apikeyMgr./tokenplan/personal/api/v2/usage"
REQUEST_TIMEOUT = 10
REFRESH_INTERVAL = 300  # seconds (5 minutes)
EXPIRY_WARNING_SECONDS = 6 * 3600  # warn when cookies expire within 6h
TZ_CN = timezone(timedelta(hours=8))  # reset times are UTC+8


def default_cookie_file() -> Path:
    """Cookie file lives outside the repo: it holds a live session credential."""
    base = os.environ.get("LOCALAPPDATA")
    root = Path(base) if base else Path.home() / ".config"
    return root / "dash-cli" / "aliyun_cookies.txt"


COOKIE_FILE = default_cookie_file()

# Matches a Cookie header inside a pasted "Copy as cURL" command or a plain
# "Cookie: ..." line; captures the header value up to quote/newline.
COOKIE_HEADER_RE = re.compile(r"cookie:\s*([^\r\n'\"]+)", re.IGNORECASE)


class SessionExpired(Exception):
    """The Aliyun console session is no longer authenticated."""


@dataclass
class CreditsInfo:
    """Parsed monthly credits quota (exact floats from the usage API)."""

    total: float
    used: float
    reset_ts: float  # epoch seconds

    @property
    def remaining(self) -> float:
        return max(self.total - self.used, 0.0)

    @property
    def remaining_fraction(self) -> float:
        return self.remaining / self.total if self.total > 0 else 0.0


def load_cookies(path: Path | None = None) -> str | None:
    """Read the cookie file. Accepts a raw Cookie header value or a whole
    pasted cURL command (the Cookie header is extracted). None if unusable."""
    path = COOKIE_FILE if path is None else path
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not text:
        return None
    match = COOKIE_HEADER_RE.search(text)
    if match:
        return match.group(1).strip()
    return text


def fetch_session(cookies: str) -> tuple[str, int | None]:
    """Return (sec_token, session_expire_ms) via the cookie-only info endpoint.

    Raises SessionExpired when the console no longer accepts the cookies
    (login redirect or ConsoleNeedLogin). Raises ValueError when the response
    shape is unexpected — that is API contract drift, not an expired session,
    and must not send the user re-pasting cookies.
    """
    resp = requests.get(
        INFO_URL,
        headers={"Cookie": cookies, "Referer": CONSOLE_URL},
        timeout=REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    try:
        payload = resp.json()
    except ValueError as exc:
        # Logged-out requests get redirected to an HTML login page.
        raise SessionExpired("session expired (login redirect)") from exc
    if payload.get("code") == "ConsoleNeedLogin":
        raise SessionExpired("console session expired")
    data = payload.get("data") or {}
    token = data.get("secToken")
    if not token:
        raise ValueError(f"unexpected session info payload: no secToken (code={payload.get('code')!r})")
    return token, data.get("sessionExpireTimeStamp")


def build_envelope(api: str, data: dict | None = None) -> dict:
    """The BroadScopeAspnGateway params envelope. Without cornerstoneParam
    the backend rejects the call with 'Bad Request'."""
    return {
        "Api": api,
        "V": "1.0",
        "Data": {
            **(data or {}),
            # one-console framework context, captured from live console
            # traffic; the gateway rejects the envelope without it.
            # p_efm = Bailian's console product code; switchAgent /
            # switchUserType = site and account-type identifiers the
            # gateway expects (values opaque, pinned by tests).
            "cornerstoneParam": {
                "feTraceId": str(uuid.uuid4()),
                "feURL": CONSOLE_URL,
                "protocol": "V2",
                "console": "ONE_CONSOLE",
                "productCode": "p_efm",
                "switchAgent": 20724499,
                "switchUserType": 3,
                "domain": "bailian.console.aliyun.com",
                "consoleSite": "BAILIAN_ALIYUN",
                "userNickName": "",
                "userPrincipalName": "",
                "xsp_lang": "zh-CN",
            },
        },
    }


def fetch_usage(cookies: str, sec_token: str) -> dict:
    """POST the usage API and return the raw JSON payload."""
    resp = requests.post(
        API_URL,
        params={
            "action": "BroadScopeAspnGateway",
            "product": "sfm_bailian",
            "api": USAGE_API,
            "_v": "",
        },
        data={
            "params": json.dumps(build_envelope(USAGE_API), separators=(",", ":")),
            "sec_token": sec_token,
            "region": "cn-beijing",
        },
        headers={
            "Cookie": cookies,
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": CONSOLE_URL,
        },
        timeout=REQUEST_TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()


def parse_usage(payload: dict) -> CreditsInfo:
    """Extract exact credits from the usage payload.

    Raises SessionExpired on ConsoleNeedLogin, ValueError on anything else
    unexpected (API contract drift should degrade, not crash the dashboard).
    """
    if payload.get("code") == "ConsoleNeedLogin":
        raise SessionExpired("console session expired")
    try:
        inner = payload["data"]["DataV2"]["data"]
        if inner.get("code") != "SUCCESS":
            raise ValueError(inner.get("msg") or "usage API error")
        data = inner["data"]
        return CreditsInfo(
            total=float(data["per1MonthTotalCredits"]),
            used=float(data["per1MonthUsedCredits"]),
            reset_ts=float(data["per1MonthResetTime"]) / 1000.0,
        )
    except (KeyError, TypeError) as exc:
        raise ValueError(f"unexpected usage payload: {exc}") from exc


def make_bar(fraction: float, width: int = 10) -> str:
    """Visual progress bar, same style as SystemStats."""
    filled = int(fraction * width)
    empty = width - filled
    return f"[{'█' * filled}{'░' * empty}]"


class TokenPlanWidget(Widget):
    """Widget displaying Token Plan credits from the Bailian console API."""

    DEFAULT_CSS = """
    TokenPlanWidget {
        height: auto;
    }
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._last: CreditsInfo | None = None
        self._status: str | None = None
        self._session_expires_ms: int | None = None

    def compose(self) -> ComposeResult:
        yield Static("Token Plan", classes="widget-title")
        yield Static(id="tokenplan-content")

    def on_mount(self) -> None:
        self.refresh_usage()
        self.set_interval(REFRESH_INTERVAL, self.refresh_usage)

    def refresh_usage(self) -> None:
        """Start a background fetch (never blocks the UI thread)."""
        self._fetch_worker()

    @work(thread=True, exclusive=True)
    def _fetch_worker(self) -> None:
        cookies = load_cookies()
        if cookies is None:
            self.app.call_from_thread(
                self._set_status,
                f"not configured — paste cookies into {COOKIE_FILE}",
            )
            return
        try:
            sec_token, expires_ms = fetch_session(cookies)
            info = parse_usage(fetch_usage(cookies, sec_token))
        except SessionExpired:
            self.app.call_from_thread(
                self._set_status, "session expired — refresh cookie file"
            )
            return
        except (requests.RequestException, ValueError) as exc:
            self.app.call_from_thread(self._set_status, f"error: {exc}")
            return
        self.app.call_from_thread(self._set_data, info, expires_ms)

    def _set_data(self, info: CreditsInfo, expires_ms: int | None) -> None:
        self._last = info
        self._session_expires_ms = expires_ms
        self._status = None
        self._update_display()

    def _set_status(self, message: str) -> None:
        self._status = message
        self._update_display()

    def _update_display(self) -> None:
        lines: list[str] = []
        info = self._last
        if info is not None:
            fraction = info.remaining_fraction
            color = "green" if fraction > 0.5 else "yellow" if fraction > 0.2 else "red"
            lines.append(f"[{color}]{make_bar(fraction)} {fraction * 100:5.1f}% left[/{color}]")
            lines.append(f"{info.remaining:,.0f} / {info.total:,.0f} credits")
            reset = datetime.fromtimestamp(info.reset_ts, TZ_CN)
            days = max(0, int((info.reset_ts - time.time()) / 86400))
            lines.append(f"[dim]resets {reset:%m-%d %H:%M} · {days}d[/dim]")
            if (
                self._session_expires_ms is not None
                and self._session_expires_ms / 1000.0 - time.time() < EXPIRY_WARNING_SECONDS
            ):
                expires = datetime.fromtimestamp(self._session_expires_ms / 1000.0, TZ_CN)
                lines.append(f"[yellow]cookies expire {expires:%m-%d %H:%M}[/yellow]")
        if self._status:
            prefix = "stale: " if info is not None else ""
            lines.append(f"[red]{prefix}{escape(self._status)}[/red]")
        if not lines:
            lines.append("[dim]loading…[/dim]")
        self.query_one("#tokenplan-content", Static).update("\n".join(lines))
