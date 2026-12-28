"""The subscription/API switch (scripts/model_client.py)."""

import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import api_usage  # noqa: E402
import model_client  # noqa: E402

KWARGS = dict(model="claude-sonnet-5-6", max_tokens=100, system="s", output_config={"effort": "low"},
              messages=[{"role": "user", "content": "hello"}])


def windows(weekly, five=0.1, days_left=None, **extra):
    resets = None if days_left is None else time.time() + days_left * 86400
    return {"status": "allowed", "unifiedWindows": {
        "seven_day": {"utilization": weekly, "resetsAt": resets}, "five_hour": {"utilization": five}}, **extra}


def reply(text="ok", **extra):
    return {"type": "result", "subtype": "success", "is_error": False, "num_turns": 1, "result": text,
            "stop_reason": "end_turn", "usage": {"input_tokens": 5, "output_tokens": 7}, **extra}


@pytest.fixture
def setup(monkeypatch, tmp_path):
    """client(mode, *outcomes): each outcome is a (result, info) or an error."""
    monkeypatch.setenv("API_USAGE_LOG", str(tmp_path / "usage.jsonl"))
    monkeypatch.delenv("WEEKLY_LIMIT_PERCENT", raising=False)
    calls = {"cli": 0, "api": 0}

    def client(mode, *outcomes):
        monkeypatch.setenv("MODEL_ROUTE", mode)
        queue = list(outcomes)

        def run_cli(*_args):
            calls["cli"] += 1
            outcome = queue.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        def create(**_kwargs):
            calls["api"] += 1
            return SimpleNamespace(content=[SimpleNamespace(type="text", text="api")], stop_reason="end_turn",
                                   model="claude-sonnet-5-6", usage=SimpleNamespace(input_tokens=1, output_tokens=1))

        monkeypatch.setattr(model_client, "run_cli", run_cli)
        api = SimpleNamespace(messages=SimpleNamespace(create=create))
        return api_usage.track(SimpleNamespace(messages=model_client.RoutedMessages(mode, lambda: api)))

    return client, calls


def text(response):
    return response.content[0].text


def test_the_api_is_the_default(monkeypatch):
    for value in ("", "typo", "api"):
        monkeypatch.setenv("MODEL_ROUTE", value)
        assert model_client.route() == "api"


def test_auto_moves_to_the_api_when_the_week_fills_up(setup):
    client, calls = setup
    c = client("auto", (reply(), windows(0.5)), (reply(), windows(0.5, days_left=5)))
    assert [text(c.messages.create(**KWARGS)) for _ in range(3)] == ["ok", "ok", "api"]
    assert calls == {"cli": 2, "api": 1}
    # A later script of the same run stays on the API.
    assert text(client("auto").messages.create(**KWARGS)) == "api"
    assert "weekly quota" in model_client.route_summary()


def test_subscription_mode_ignores_the_threshold_but_not_extra_charges(setup):
    client, _ = setup
    c = client("subscription", (reply(), windows(0.95)), (reply(), windows(1.0, isUsingOverage=True)))
    assert [text(c.messages.create(**KWARGS)) for _ in range(3)] == ["ok", "ok", "api"]


def test_weekly_limit_can_be_set(setup, monkeypatch):
    halfway = windows(0.4, days_left=3.5)  # heading for 80%
    assert not model_client.limit_reason(halfway, "auto")
    monkeypatch.setenv("WEEKLY_LIMIT_PERCENT", "75")
    assert model_client.limit_reason(halfway, "auto")


@pytest.mark.parametrize("used, days_left, leaves", [
    (0.80, 0.25, False),  # nearly over: fine
    (0.50, 5, True),      # half gone after two days
    (0.40, 0.46, False),
    (0.20, 6.5, False),   # first day: too early for a trend
    (0.96, 0.1, True),    # practically full whatever the trend
    (0.96, None, True),   # no reset time reported
    (0.80, None, False),
])
def test_the_week_goes_by_trend(used, days_left, leaves):
    assert bool(model_client.limit_reason(windows(used, days_left=days_left), "auto")) is leaves


def test_the_five_hour_quota_goes_by_what_is_used_now():
    assert model_client.limit_reason(windows(0.1, five=0.91), "auto")
    assert not model_client.limit_reason(windows(0.1, five=0.89), "auto")


@pytest.mark.parametrize("bad", [
    FileNotFoundError("claude"),
    (reply(is_error=True), {}),
    (reply(""), {}),
    (reply(num_turns=2), {}),
    (reply("write to owner@example.com"), {}),
])
def test_a_failed_call_falls_back_to_the_api(setup, bad):
    client, calls = setup
    c = client("subscription", bad, (reply(), windows(0.1)))
    assert [text(c.messages.create(**KWARGS)) for _ in range(2)] == ["api", "ok"]


def test_two_failures_in_a_row_end_the_subscription_route(setup):
    client, calls = setup
    c = client("subscription", RuntimeError("x"), RuntimeError("x"))
    assert [text(c.messages.create(**KWARGS)) for _ in range(3)] == ["api"] * 3
    assert calls == {"cli": 2, "api": 3}


def test_calls_with_tools_use_the_api(setup):
    client, calls = setup
    client("auto").messages.create(tools=[{"name": "web_search"}], **KWARGS)
    assert calls == {"cli": 0, "api": 1}


def test_the_api_key_never_reaches_claude_code(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "key")
    seen = {}

    def run(_command, env, **_kwargs):
        seen.update(env)
        return SimpleNamespace(stdout=json.dumps(reply()), stderr="", returncode=0)

    monkeypatch.setattr(model_client.subprocess, "run", run)
    model_client.run_cli("m", "s", "p", "low")
    assert "ANTHROPIC_API_KEY" not in seen


def test_the_report_separates_plan_and_api_cost(setup):
    client, _ = setup
    c = client("subscription", (reply(usage={"input_tokens": 0, "output_tokens": 100000}), windows(0.3)))
    c.messages.create(**KWARGS)
    report = api_usage.summary(api_usage._log_path())
    assert "On the subscription: $1.00" in report and "Billed by the API: $0.00" in report
    assert "weekly 30% -> 30%" in report
