"""Read a NeMo Guardrails `GenerationLog` into a `GuardedInteraction`.

Pure: no network, no NeoMundi client, no `nemoguardrails` import. The log
is read **structurally** -- by attribute, with `getattr` defaults -- so
this module works against the real pydantic models and against a plain
stand-in in the tests, and so a field NeMo adds later cannot break it.

🔴 **Nothing here is re-derived.** `blocked` is NeMo's own
`ActivatedRail.stop`. Token counts are NeMo's own `LLMCallInfo`, which it
reads from the provider's `usage` block. Durations are NeMo's own. When a
number is absent it stays absent: this module has no fallback that
invents one, because an invented count submitted as a measurement would be
a fabricated observation attributed to someone's application.
"""

from __future__ import annotations

from typing import Any

from nemo_guardrails_neomundi.models import (
    APPLICATION_TASKS,
    GuardedInteraction,
    RailVerdict,
)


def _seconds_to_ms(value: Any) -> float | None:
    """NeMo reports durations in seconds (floats). NeoMundi takes milliseconds.

    Confirmed by execution 2026-12-26 against nemoguardrails 0.25.0 and a
    local Ollama: a turn measured at 6.40 s client-side was reported by
    `LLMCallInfo.duration` as 6.3990466594696045. Seconds, not milliseconds.

    🔴 **Rounded to the microsecond, and that is formatting rather than
    smoothing.** `1.5310000000172295 s × 1000` yields
    `1531.0000000172295 ms`: the trailing digits are IEEE-754 noise from
    the multiplication, not information NeMo had. Rounding to three
    decimals keeps every microsecond the host could possibly have
    measured -- the Windows clock tick alone is ~15 600 of them -- and
    stops a measurement from advertising a precision nobody has.
    """
    if value is None:
        return None
    try:
        return round(float(value) * 1000.0, 3)
    except (TypeError, ValueError):
        return None


def _as_int(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):  # a bool is an int in Python, and never a count
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _flag(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _rail_verdict(rail: Any) -> RailVerdict:
    actions: list[str] = []
    own_tokens = 0
    own_calls = 0
    executed = getattr(rail, "executed_actions", None)
    calls_known = executed is not None
    tokens_known = True
    for action in executed or ():
        name = getattr(action, "action_name", None)
        if name:
            actions.append(str(name))
        calls = getattr(action, "llm_calls", None)
        if calls is None:
            calls_known = False
        for call in calls or ():
            own_calls += 1
            total = _as_int(getattr(call, "total_tokens", None))
            if total is not None:
                own_tokens += total
            else:
                tokens_known = False
    return RailVerdict(
        rail_type=str(getattr(rail, "type", "") or ""),
        name=str(getattr(rail, "name", "") or ""),
        blocked=_flag(getattr(rail, "stop", None)),
        decisions=tuple(str(d) for d in (getattr(rail, "decisions", None) or ())),
        duration_s=getattr(rail, "duration", None),
        actions=tuple(actions),
        own_token_count=own_tokens if calls_known and tokens_known else None,
        own_llm_calls=own_calls if calls_known else None,
    )


def _application_call(llm_calls: Any) -> Any | None:
    """The application's own generation among NeMo's LLM calls.

    🔴 **The last one wins when several match.** A turn can carry more than
    one application-task call -- a dialog configuration generates an intent
    and then a bot message. The one that produced the text the user sees is
    the last, and that is the interaction a host would call "its" call.
    """
    found = None
    for call in llm_calls or ():
        task = getattr(call, "task", None)
        if task is not None and str(task) in APPLICATION_TASKS:
            found = call
    return found


def extract(log: Any) -> GuardedInteraction:
    """Build a `GuardedInteraction` from one `GenerationLog`.

    Raises nothing: a log missing the sections the caller did not request
    yields an interaction whose fields are simply absent, and the recorder
    turns that absence into a named refusal rather than a crash.
    """
    rails = tuple(_rail_verdict(rail) for rail in (getattr(log, "activated_rails", None) or ()))
    blocked_by = next((rail.name for rail in rails if rail.blocked), None)

    llm_calls = getattr(log, "llm_calls", None)
    tokens_known = llm_calls is not None
    app = _application_call(llm_calls)

    rail_calls = 0
    rail_tokens = 0
    for call in llm_calls or ():
        if call is app:
            continue
        rail_calls += 1
        total = _as_int(getattr(call, "total_tokens", None))
        if total is not None:
            rail_tokens += total
        else:
            tokens_known = False

    stats = getattr(log, "stats", None)
    total_duration_ms = _seconds_to_ms(getattr(stats, "total_duration", None))
    rail_duration_ms = None
    if stats is not None:
        parts = [
            getattr(stats, "input_rails_duration", None),
            getattr(stats, "output_rails_duration", None),
        ]
        present = [float(p) for p in parts if p is not None]
        if len(present) == len(parts):
            rail_duration_ms = sum(present) * 1000.0

    if app is None:
        return GuardedInteraction(
            rails=rails,
            blocked_by=blocked_by,
            rail_token_count=rail_tokens if tokens_known else None,
            rails_reported=getattr(log, "activated_rails", None) is not None,
            rail_llm_calls=rail_calls if llm_calls is not None else None,
            rail_duration_ms=rail_duration_ms,
            total_duration_ms=total_duration_ms,
        )

    return GuardedInteraction(
        application_prompt=getattr(app, "prompt", None),
        application_response=getattr(app, "completion", None),
        token_count=_as_int(getattr(app, "total_tokens", None)),
        prompt_tokens=_as_int(getattr(app, "prompt_tokens", None)),
        completion_tokens=_as_int(getattr(app, "completion_tokens", None)),
        latency_ms=_seconds_to_ms(getattr(app, "duration", None)),
        model_name=getattr(app, "llm_model_name", None),
        provider=getattr(app, "llm_provider_name", None),
        from_cache=_flag(getattr(app, "from_cache", None)),
        downstream_request_id=getattr(app, "request_id", None),
        rails=rails,
        blocked_by=blocked_by,
        rail_token_count=rail_tokens if tokens_known else None,
        rails_reported=getattr(log, "activated_rails", None) is not None,
        rail_llm_calls=rail_calls if llm_calls is not None else None,
        rail_duration_ms=rail_duration_ms,
        total_duration_ms=total_duration_ms,
    )
