"""Which account pays for the pipeline's model calls (user's call, 2026-12-28).

`make_client()` returns a client with the one method the pipeline uses,
messages.create. MODEL_ROUTE (the GitHub variable DRAFTER_ROUTE) picks:

- "api": the Anthropic API, billed per token. Also when the variable is unset.
- "subscription": Claude Code (`claude -p`) on the owner's Claude plan, with
  the API as backup for a call that fails.
- "auto": like "subscription", but the rest of the run moves to the API when
  the plan's weekly quota is heading for WEEKLY_LIMIT_PERCENT (default 100) or
  more by its reset at the week's pace so far, or is 95% used already, or when
  the five-hour quota is 90% used. The week goes by trend because 80% used is
  fine hours before the reset and 50% after two days is not (user's call,
  2026-12-28). Claude Code reports both quotas with every reply.

Both subscription routes leave the plan as soon as it starts charging extra
usage. Calls with tools (the web-search finder) always use the API. The state
file next to API_USAGE_LOG carries a switch over to the run's later scripts.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

from api_usage import track

CLI_TIMEOUT_SECONDS = 300
MAX_CLI_FAILURES = 2  # then the rest of the run uses the API
FIVE_HOUR_LIMIT = 0.90
WEEKLY_HARD_LIMIT = 0.95
WEEK_SECONDS = 7 * 24 * 3600
# Before this much of the week has passed, one busy evening looks like a trend.
TREND_FROM_SECONDS = 24 * 3600
DEFAULT_SYSTEM = "Follow the user's instructions exactly and reply with only what they ask for."
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
# The key must not reach the CLI: with it set, `claude -p` bills the API.
_HIDDEN_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


def route() -> str:
    value = os.environ.get("MODEL_ROUTE", "").strip().lower()
    if value and value not in ("api", "subscription", "auto"):
        print(f"Unknown MODEL_ROUTE {value!r} -- using the API.", file=sys.stderr)
    return value if value in ("subscription", "auto") else "api"


def available() -> bool:
    """Whether model calls can be made at all (a local run may have no key)."""
    return bool(os.environ.get("ANTHROPIC_API_KEY")) or route() != "api"


def weekly_limit() -> float:
    try:
        percent = float(os.environ.get("WEEKLY_LIMIT_PERCENT") or 100)
    except ValueError:
        percent = 100
    return percent / 100


def _state_path() -> str | None:
    log = os.environ.get("API_USAGE_LOG")
    return f"{log}.route.json" if log else None


def load_state() -> dict:
    try:
        with open(_state_path() or "", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def weekly_projection(window: dict) -> float | None:
    """Share of the weekly quota used by the reset at the pace so far, or None
    on the week's first day or without a reset time."""
    used, resets = window.get("utilization"), window.get("resetsAt")
    if used is None or not resets:
        return None
    elapsed = WEEK_SECONDS - (resets - time.time())
    if not TREND_FROM_SECONDS <= elapsed <= WEEK_SECONDS:
        return None
    return used * WEEK_SECONDS / elapsed


def limit_reason(info: dict, mode: str) -> str:
    """Why the run should leave the plan, from a rate_limit_event; "" if not."""
    if info.get("isUsingOverage"):
        return "the plan started charging extra usage"
    if info.get("status") == "rejected":
        return "the plan's limit is reached"
    if mode != "auto":
        return ""
    windows = info.get("unifiedWindows") or {}
    week = windows.get("seven_day") or {}
    projected = weekly_projection(week)
    if projected is not None and projected >= weekly_limit():
        return f"{week['utilization']:.0%} of the weekly quota is used, heading for {projected:.0%} by the reset"
    for key, name, limit in (("seven_day", "weekly", WEEKLY_HARD_LIMIT), ("five_hour", "five-hour", FIVE_HOUR_LIMIT)):
        used = (windows.get(key) or {}).get("utilization") or 0
        if used >= limit:
            return f"{used:.0%} of the {name} quota is used (limit {limit:.0%})"
    return ""


def parse_stream(stdout: str) -> tuple[dict, dict]:
    """The result event and the last rate-limit info in a stream-json run."""
    result, info = {}, {}
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "result":
            result = event
        elif event.get("type") == "rate_limit_event":
            info = event.get("rate_limit_info") or {}
    return result, info


def run_cli(model: str, system: str, prompt: str, effort: str | None) -> tuple[dict, dict]:
    env = {k: v for k, v in os.environ.items() if k not in _HIDDEN_ENV}
    # An empty folder, so no project instructions or settings are picked up.
    with tempfile.TemporaryDirectory() as folder, tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8") as sysfile:
        sysfile.write(system)
        sysfile.flush()
        command = [
            "claude", "-p", "--model", model, "--system-prompt-file", sysfile.name,
            "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--safe-mode",
            "--disable-slash-commands", "--no-session-persistence",
            "--output-format", "stream-json", "--verbose",
        ]
        if effort:
            command += ["--effort", effort]
        done = subprocess.run(
            command, input=prompt, capture_output=True, text=True, encoding="utf-8",
            cwd=folder, env=env, timeout=CLI_TIMEOUT_SECONDS,
        )
    result, info = parse_stream(done.stdout)
    if not result:
        raise RuntimeError(f"no result (exit {done.returncode}): {done.stderr.strip()[:200]}")
    return result, info


def to_response(result: dict, model: str, prompt: str):
    """An API-shaped response, or an error when the reply can't be trusted."""
    text = result.get("result") or ""
    if result.get("is_error") or result.get("subtype") != "success":
        raise RuntimeError(f"Claude Code error: {text[:200] or result.get('subtype')}")
    if not text.strip():
        raise RuntimeError("empty reply")
    # More than one turn means the reply was continued, and only its last
    # part is in the result.
    if result.get("num_turns", 1) != 1:
        raise RuntimeError(f"reply took {result['num_turns']} turns")
    # Claude Code puts the account's email address in the model's context.
    if set(_EMAIL_RE.findall(text)) - set(_EMAIL_RE.findall(prompt)):
        raise RuntimeError("reply contains an email address that was not in the prompt")
    usage = result.get("usage") or {}
    return SimpleNamespace(
        model=model,
        route="subscription",
        stop_reason=result.get("stop_reason") or "end_turn",
        content=[SimpleNamespace(type="text", text=text)],
        usage=SimpleNamespace(**{k: usage.get(k) or 0 for k in (
            "input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")}),
    )


class RoutedMessages:
    def __init__(self, mode: str, make_api):
        self.mode = mode
        self._make_api = make_api
        self._api = None
        self.state = load_state()

    def _save(self) -> None:
        path = _state_path()
        if path:
            try:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(self.state, f)
            except OSError:
                pass  # the next script finds the limit again by itself

    def _leave_plan(self, reason: str) -> None:
        self.state["switched"] = reason
        print(f"Model calls: the rest of this run uses the API ({reason}).", file=sys.stderr)

    def _note_limits(self, info: dict) -> None:
        windows = info.get("unifiedWindows") or {}
        used = {k: (windows.get(k) or {}).get("utilization") for k in ("seven_day", "five_hour")}
        if any(v is not None for v in used.values()):
            self.state.setdefault("first", used)
            self.state["last"] = used
            self.state["projected"] = weekly_projection(windows.get("seven_day") or {})
        reason = limit_reason(info, self.mode)
        if reason and not self.state.get("switched"):
            self._leave_plan(reason)

    def _api_create(self, kwargs: dict):
        if self._api is None:
            self._api = self._make_api()
        return self._api.messages.create(**kwargs)

    def create(self, **kwargs):
        messages = kwargs.get("messages") or []
        simple = (
            not kwargs.get("tools") and len(messages) == 1 and isinstance(messages[0].get("content"), str)
        )
        if not simple or self.state.get("switched"):
            return self._api_create(kwargs)
        system = kwargs.get("system") or DEFAULT_SYSTEM
        if isinstance(system, list):
            system = "\n\n".join(block["text"] for block in system)
        prompt = messages[0]["content"]
        try:
            result, info = run_cli(kwargs["model"], system, prompt, (kwargs.get("output_config") or {}).get("effort"))
            self._note_limits(info)
            response = to_response(result, kwargs["model"], system + prompt)
            self.state["failures"] = 0
            self._save()
            return response
        except Exception as exc:  # noqa: BLE001 -- the API is the backup for any failure
            print(f"  Subscription call failed ({type(exc).__name__}: {exc}) -- using the API.", file=sys.stderr)
            self.state["failures"] = self.state.get("failures", 0) + 1
            if self.state["failures"] >= MAX_CLI_FAILURES and not self.state.get("switched"):
                self._leave_plan(f"{MAX_CLI_FAILURES} subscription calls in a row failed")
            self._save()
        return self._api_create(kwargs)


def make_client(max_retries: int = 2):
    def make_api():
        import anthropic

        return anthropic.Anthropic(max_retries=max_retries)

    mode = route()
    if mode == "api":
        return track(make_api())
    return track(SimpleNamespace(messages=RoutedMessages(mode, make_api)))


def route_summary() -> str:
    """One line for the PR: which route ran and how full the plan is."""
    mode = route()
    if mode == "api":
        return "Route: API."
    state = load_state()
    line = f"Route: {mode}."
    first, last = state.get("first"), state.get("last")
    if last:
        def pct(v):
            return "?" if v is None else f"{v:.0%}"
        line += (
            f" Plan used before and after: weekly {pct(first['seven_day'])} -> {pct(last['seven_day'])},"
            f" five-hour {pct(first['five_hour'])} -> {pct(last['five_hour'])}."
        )
        if state.get("projected") is not None:
            line += f" Weekly quota heading for {pct(state['projected'])} by the reset."
    if state.get("switched"):
        line += f" **Moved to the API during the run: {state['switched']}.**"
    return line
