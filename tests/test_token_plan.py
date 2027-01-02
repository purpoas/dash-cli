"""Tests for the Token Plan credits widget.

Follows test_behavior.py conventions: exact output strings pinned, headless
HostApp for widget rendering, mocked network. The usage payload below is a
real recorded response from the Bailian console API (2027-01-02).

Run with:  .venv/Scripts/python.exe -m unittest discover -s tests -v
"""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from textual.app import App, ComposeResult
from textual.widgets import Static

from dash_cli.widgets import token_plan as tp
from dash_cli.widgets.token_plan import (
    CreditsInfo,
    SessionExpired,
    TokenPlanWidget,
    build_envelope,
    load_cookies,
    make_bar,
    parse_usage,
)

# Real recorded usage API response (exact floats).
USAGE_PAYLOAD = {
    "code": "200",
    "data": {
        "DataV2": {
            "ret": ["SUCCESS::接口调用成功"],
            "data": {
                "msg": "Success.",
                "code": "SUCCESS",
                "data": {
                    "per1MonthPercentage": 0.4899843336,
                    "promoUsedCredits": 0.0,
                    "promoTotalCredits": 0.0,
                    "per1MonthUsedCredits": 9799.686672,
                    "per1MonthTotalCredits": 20000.0,
                    "per1MonthResetTime": 1801497600000,
                },
                "requestId": "f26e9838-4160-4277-b9fa-cc3bf3608b53",
                "success": True,
            },
        },
        "success": True,
        "httpStatus": 200,
        "errorCode": "",
        "api": tp.USAGE_API,
        "errorMsg": "",
    },
    "httpStatusCode": "200",
    "requestId": "f26e9838-4160-4277-b9fa-cc3bf3608b53",
    "successResponse": True,
}

# 2027-01-02 17:55:18 UTC+8 — freezes "days left" and expiry warnings.
FIXED_NOW = 1798883718.0
FAR_EXPIRY_MS = int((FIXED_NOW + 48 * 3600) * 1000)

SUCCESS_TEXT = (
    "[green][█████░░░░░]  51.0% left[/green]\n"
    "10,200 / 20,000 credits\n"
    "[dim]resets 02-02 00:00 · 30d[/dim]"
)


def content_of(static: Static) -> str:
    """Read the raw string last passed to Static.update()."""
    return static._Static__content


class HostApp(App):
    """Minimal headless host for a single widget."""

    def __init__(self, widget):
        super().__init__()
        self._widget = widget

    def compose(self) -> ComposeResult:
        yield self._widget


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------
class TestParseUsage(unittest.TestCase):
    def test_real_payload(self):
        info = parse_usage(USAGE_PAYLOAD)
        self.assertEqual(info.total, 20000.0)
        self.assertEqual(info.used, 9799.686672)
        self.assertEqual(info.reset_ts, 1801497600.0)
        self.assertAlmostEqual(info.remaining, 10200.313328, places=6)
        self.assertAlmostEqual(info.remaining_fraction, 0.5100156664, places=9)

    def test_need_login_raises_session_expired(self):
        with self.assertRaises(SessionExpired):
            parse_usage({"code": "ConsoleNeedLogin", "message": "请登录"})

    def test_missing_fields_raise_value_error(self):
        with self.assertRaises(ValueError):
            parse_usage({"data": {}})

    def test_inner_error_code_raises_value_error(self):
        payload = {"data": {"DataV2": {"data": {"code": "FAIL", "msg": "nope"}}}}
        with self.assertRaisesRegex(ValueError, "nope"):
            parse_usage(payload)

    def test_zero_total_fraction_is_zero(self):
        info = CreditsInfo(total=0.0, used=0.0, reset_ts=0.0)
        self.assertEqual(info.remaining_fraction, 0.0)
        self.assertEqual(info.remaining, 0.0)

    def test_used_over_total_clamps_remaining(self):
        info = CreditsInfo(total=100.0, used=150.0, reset_ts=0.0)
        self.assertEqual(info.remaining, 0.0)


# --------------------------------------------------------------------------
# Envelope / request contract (regression guard against API drift)
# --------------------------------------------------------------------------
class TestEnvelope(unittest.TestCase):
    def test_structure(self):
        env = build_envelope("some.api", {"commodityCode": "x"})
        self.assertEqual(env["Api"], "some.api")
        self.assertEqual(env["V"], "1.0")
        self.assertEqual(env["Data"]["commodityCode"], "x")
        cs = env["Data"]["cornerstoneParam"]
        self.assertEqual(cs["protocol"], "V2")
        self.assertEqual(cs["console"], "ONE_CONSOLE")
        self.assertEqual(cs["productCode"], "p_efm")
        self.assertEqual(cs["consoleSite"], "BAILIAN_ALIYUN")
        self.assertEqual(cs["domain"], "bailian.console.aliyun.com")
        self.assertEqual(cs["switchAgent"], 20724499)
        self.assertEqual(cs["switchUserType"], 3)
        self.assertEqual(cs["xsp_lang"], "zh-CN")
        self.assertEqual(cs["feURL"], tp.CONSOLE_URL)
        self.assertTrue(cs["feTraceId"])

    def test_fetch_usage_request_shape(self):
        resp = SimpleNamespace(raise_for_status=lambda: None,
                               json=lambda: USAGE_PAYLOAD)
        with mock.patch("dash_cli.widgets.token_plan.requests.post",
                        return_value=resp) as post:
            payload = tp.fetch_usage("CK", "TOK")
        self.assertIs(payload, USAGE_PAYLOAD)
        _, kwargs = post.call_args
        self.assertEqual(kwargs["params"], {
            "action": "BroadScopeAspnGateway",
            "product": "sfm_bailian",
            "api": tp.USAGE_API,
            "_v": "",
        })
        self.assertEqual(kwargs["data"]["sec_token"], "TOK")
        self.assertEqual(kwargs["data"]["region"], "cn-beijing")
        self.assertIn('"Api"', kwargs["data"]["params"])
        self.assertIn("cornerstoneParam", kwargs["data"]["params"])
        self.assertEqual(kwargs["headers"]["Cookie"], "CK")
        self.assertEqual(kwargs["headers"]["Content-Type"],
                         "application/x-www-form-urlencoded")


# --------------------------------------------------------------------------
# Session info
# --------------------------------------------------------------------------
class TestFetchSession(unittest.TestCase):
    def _resp(self, payload=None, json_error=False):
        if json_error:
            return SimpleNamespace(raise_for_status=lambda: None,
                                   json=mock.Mock(side_effect=ValueError("html")))
        return SimpleNamespace(raise_for_status=lambda: None,
                               json=lambda: payload)

    def test_success_returns_token_and_expiry(self):
        payload = {"code": "200", "data": {"secToken": "TOK",
                                           "sessionExpireTimeStamp": 123}}
        with mock.patch("dash_cli.widgets.token_plan.requests.get",
                        return_value=self._resp(payload)):
            token, expires = tp.fetch_session("CK")
        self.assertEqual(token, "TOK")
        self.assertEqual(expires, 123)

    def test_need_login_raises(self):
        with mock.patch("dash_cli.widgets.token_plan.requests.get",
                        return_value=self._resp({"code": "ConsoleNeedLogin"})):
            with self.assertRaises(SessionExpired):
                tp.fetch_session("CK")

    def test_html_redirect_raises(self):
        with mock.patch("dash_cli.widgets.token_plan.requests.get",
                        return_value=self._resp(json_error=True)):
            with self.assertRaises(SessionExpired):
                tp.fetch_session("CK")

    def test_missing_token_is_contract_drift_not_expiry(self):
        with mock.patch("dash_cli.widgets.token_plan.requests.get",
                        return_value=self._resp({"code": "200", "data": {}})):
            with self.assertRaises(ValueError):
                tp.fetch_session("CK")


# --------------------------------------------------------------------------
# Cookie file loading
# --------------------------------------------------------------------------
class TestLoadCookies(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "cookies.txt"

    def test_missing_file(self):
        self.assertIsNone(load_cookies(self.path))

    def test_empty_file(self):
        self.path.write_text("   \n", encoding="utf-8")
        self.assertIsNone(load_cookies(self.path))

    def test_raw_cookie_value(self):
        self.path.write_text("login_aliyunid_ticket=abc; other=def\n",
                             encoding="utf-8")
        self.assertEqual(load_cookies(self.path),
                         "login_aliyunid_ticket=abc; other=def")

    def test_pasted_curl_single_quotes(self):
        self.path.write_text(
            "curl 'https://bailian-cs.console.aliyun.com/data/api.json' \\\n"
            "  -H 'Cookie: login_aliyunid_ticket=abc; cna=xyz' \\\n"
            "  -H 'content-type: application/x-www-form-urlencoded'\n",
            encoding="utf-8",
        )
        self.assertEqual(load_cookies(self.path),
                         "login_aliyunid_ticket=abc; cna=xyz")

    def test_pasted_curl_double_quotes(self):
        self.path.write_text(
            'curl "https://x" -H "Cookie: a=1; b=2" --data-raw "params=%7B%7D"',
            encoding="utf-8",
        )
        self.assertEqual(load_cookies(self.path), "a=1; b=2")


# --------------------------------------------------------------------------
# Bar rendering
# --------------------------------------------------------------------------
class TestMakeBar(unittest.TestCase):
    def test_fractions(self):
        self.assertEqual(make_bar(0.0), "[░░░░░░░░░░]")
        self.assertEqual(make_bar(0.5), "[█████░░░░░]")
        self.assertEqual(make_bar(1.0), "[██████████]")

    def test_custom_width(self):
        self.assertEqual(make_bar(0.25, width=4), "[█░░░]")


# --------------------------------------------------------------------------
# Widget rendering (headless, network mocked)
# --------------------------------------------------------------------------
class TestTokenPlanWidget(unittest.IsolatedAsyncioTestCase):
    def _patch_net(self, cookies="CK", session=("TOK", FAR_EXPIRY_MS),
                   usage=None, usage_side_effect=None):
        usage = usage if usage is not None else USAGE_PAYLOAD
        stack = [
            mock.patch("dash_cli.widgets.token_plan.load_cookies",
                       return_value=cookies),
            mock.patch("dash_cli.widgets.token_plan.fetch_session",
                       return_value=session),
            mock.patch("dash_cli.widgets.token_plan.time.time",
                       return_value=FIXED_NOW),
        ]
        if usage_side_effect is not None:
            stack.append(mock.patch("dash_cli.widgets.token_plan.fetch_usage",
                                    side_effect=usage_side_effect))
        else:
            stack.append(mock.patch("dash_cli.widgets.token_plan.fetch_usage",
                                    return_value=usage))
        for m in stack:
            m.start()
            self.addCleanup(m.stop)

    async def _settled(self, app, pilot):
        await app.workers.wait_for_complete()
        await pilot.pause()
        await pilot.pause()

    async def test_success_render(self):
        self._patch_net()
        widget = TokenPlanWidget()
        app = HostApp(widget)
        async with app.run_test(size=(160, 45)) as pilot:
            await self._settled(app, pilot)
            text = content_of(widget.query_one("#tokenplan-content", Static))
        self.assertEqual(text, SUCCESS_TEXT)

    async def test_not_configured(self):
        self._patch_net(cookies=None)
        widget = TokenPlanWidget()
        app = HostApp(widget)
        async with app.run_test(size=(160, 45)) as pilot:
            await self._settled(app, pilot)
            text = content_of(widget.query_one("#tokenplan-content", Static))
        self.assertIn("not configured", text)
        self.assertIn(str(tp.COOKIE_FILE), text)

    async def test_session_expired(self):
        self._patch_net()
        with mock.patch("dash_cli.widgets.token_plan.fetch_session",
                        side_effect=SessionExpired("gone")):
            widget = TokenPlanWidget()
            app = HostApp(widget)
            async with app.run_test(size=(160, 45)) as pilot:
                await self._settled(app, pilot)
                text = content_of(widget.query_one("#tokenplan-content", Static))
        self.assertIn("session expired", text)

    async def test_error_keeps_last_data_as_stale(self):
        import requests as rq
        self._patch_net(usage_side_effect=[USAGE_PAYLOAD,
                                           rq.ConnectionError("net down")])
        widget = TokenPlanWidget()
        app = HostApp(widget)
        async with app.run_test(size=(160, 45)) as pilot:
            await self._settled(app, pilot)
            widget.refresh_usage()
            await self._settled(app, pilot)
            text = content_of(widget.query_one("#tokenplan-content", Static))
        self.assertIn("10,200 / 20,000 credits", text)
        self.assertIn("stale: error: net down", text)

    async def test_expiry_warning_within_six_hours(self):
        soon_ms = int((FIXED_NOW + 3600) * 1000)
        self._patch_net(session=("TOK", soon_ms))
        widget = TokenPlanWidget()
        app = HostApp(widget)
        async with app.run_test(size=(160, 45)) as pilot:
            await self._settled(app, pilot)
            text = content_of(widget.query_one("#tokenplan-content", Static))
        self.assertIn("[yellow]cookies expire 01-02 18:55[/yellow]", text)

    async def test_low_balance_turns_red(self):
        low = {"data": {"DataV2": {"data": {"code": "SUCCESS", "data": {
            "per1MonthTotalCredits": 20000.0,
            "per1MonthUsedCredits": 19000.0,
            "per1MonthResetTime": 1801497600000,
        }}}}}
        self._patch_net(usage=low)
        widget = TokenPlanWidget()
        app = HostApp(widget)
        async with app.run_test(size=(160, 45)) as pilot:
            await self._settled(app, pilot)
            text = content_of(widget.query_one("#tokenplan-content", Static))
        self.assertTrue(text.startswith("[red][░░░░░░░░░░]   5.0% left[/red]"))


if __name__ == "__main__":
    unittest.main()
