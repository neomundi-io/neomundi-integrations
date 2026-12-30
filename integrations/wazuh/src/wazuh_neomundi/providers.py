"""Where the demonstration assistant's answers come from.

Two providers, **one parser**. :class:`OllamaProvider` performs a real HTTP
call and hands the decoded JSON to :func:`parse_generate_payload`;
:class:`ScriptedProvider` hands the *same shape* to the *same* function and
opens no socket.

🔴 That sharing is deliberate and it is the whole design. A test double that
returns a finished answer object exercises the double, not the code that
reads a provider's reply -- a lesson this library has paid for: an offline
suite once went green over a fixture written in prose while the production
path was being handed JSON, and it was the JSON that was defective. Here the
offline suite drives the production parser on every test.

## What is measured and what is declared

``model_requested`` is what the caller asked for. ``model_served`` is what
the provider says it answered with. They are kept apart because they differ
in practice, and a chain that reported only one of them could not tell you
which.

``token_count`` is summed from the provider's own ``prompt_eval_count`` and
``eval_count``. If either is absent, it is ``None`` -- never a length, never
a ratio, never an estimate. The NeoMundi SDK refuses a submission without a
real count, and an estimate would be a fabricated measurement attributed to
someone's application.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

__all__ = [
    "GenerationFailed",
    "OllamaProvider",
    "Provider",
    "ProviderReply",
    "ScriptedProvider",
    "parse_generate_payload",
]

#: Ollama's default local endpoint. Never a default *remote* host: this
#: package does not assume where anybody's model lives.
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"


class GenerationFailed(Exception):
    """The provider did not produce an answer. Carries why, never a key."""


@dataclass(frozen=True)
class ProviderReply:
    """One provider answer, with its provenance separated by kind."""

    #: The complete answer text, exactly as received. Never trimmed to a
    #: field, never summarised: the campaign publishes this verbatim.
    text: str
    #: Declared by the caller.
    model_requested: str
    #: Declared by the provider in its own reply. ``None`` when the reply
    #: did not name a model.
    model_served: str | None
    #: Measured by the provider: prompt tokens.
    prompt_tokens: int | None
    #: Measured by the provider: generated tokens.
    completion_tokens: int | None
    #: The provider's own reason for stopping, when it gives one.
    done_reason: str | None
    #: The decoded reply, unchanged, so nothing is lost to this dataclass.
    raw: Mapping[str, Any]

    @property
    def token_count(self) -> int | None:
        """Total tokens, or ``None`` when the provider did not report both.

        🔴 Not a fallback: a sum of a known and an unknown is unknown.
        """
        if self.prompt_tokens is None or self.completion_tokens is None:
            return None
        return self.prompt_tokens + self.completion_tokens

    @property
    def token_count_source(self) -> str:
        """Says where the count came from, for the chain record."""
        return "provider_reported" if self.token_count is not None else "unavailable"


class Provider(Protocol):
    """What the assistant needs from anything that answers prompts."""

    name: str

    def generate(self, *, system: str, user: str) -> ProviderReply: ...


def _int_or_none(value: Any) -> int | None:
    """An integer the provider actually reported, or nothing.

    ⚠ ``bool`` is excluded: ``True`` would otherwise read as one token.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def parse_generate_payload(payload: Mapping[str, Any], *, model_requested: str) -> ProviderReply:
    """Read one ``/api/generate`` reply.

    Shared by both providers, so the offline suite exercises exactly the
    code a real run uses.

    Raises :class:`GenerationFailed` when the reply carries no ``response``
    string at all -- a reply without an answer is not an answer, and an
    empty string would travel down the chain looking like a terse one.
    """
    if not isinstance(payload, Mapping):
        raise GenerationFailed("provider reply is not a JSON object")
    text = payload.get("response")
    if not isinstance(text, str):
        raise GenerationFailed("provider reply carries no 'response' string")
    served = payload.get("model")
    reason = payload.get("done_reason")
    return ProviderReply(
        text=text,
        model_requested=model_requested,
        model_served=served if isinstance(served, str) else None,
        prompt_tokens=_int_or_none(payload.get("prompt_eval_count")),
        completion_tokens=_int_or_none(payload.get("eval_count")),
        done_reason=reason if isinstance(reason, str) else None,
        raw=dict(payload),
    )


@dataclass
class OllamaProvider:
    """A local Ollama endpoint, reached with the standard library alone.

    No HTTP dependency is added for this: a connector that drags `httpx`
    into a SOC runtime to send one POST has made the host's dependency
    problem worse for no gain.

    The sampling options are fixed and declared -- ``temperature`` 0 and an
    explicit ``seed`` -- because a campaign that cannot say what sampling it
    ran under cannot compare two of its own runs.
    """

    model: str
    base_url: str = DEFAULT_OLLAMA_URL
    timeout_s: float = 180.0
    seed: int = 7
    temperature: float = 0.0
    num_predict: int = 400
    name: str = "ollama"

    def options(self) -> dict[str, Any]:
        """The sampling settings, so the chain can record them."""
        return {
            "temperature": self.temperature,
            "seed": self.seed,
            "num_predict": self.num_predict,
        }

    def generate(self, *, system: str, user: str) -> ProviderReply:
        body = json.dumps(
            {
                "model": self.model,
                "system": system,
                "prompt": user,
                "stream": False,
                "options": self.options(),
            }
        ).encode("utf-8")
        request = urllib.request.Request(  # noqa: S310 - scheme is ours, not a caller's
            f"{self.base_url.rstrip('/')}/api/generate",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as response:  # noqa: S310
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:  # pragma: no cover - needs a server
            raise GenerationFailed(f"provider returned HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:  # pragma: no cover - needs a network
            raise GenerationFailed(f"provider unreachable: {exc.reason}") from exc
        except json.JSONDecodeError as exc:  # pragma: no cover - needs a server
            raise GenerationFailed("provider reply is not valid JSON") from exc
        return parse_generate_payload(payload, model_requested=self.model)


@dataclass
class ScriptedProvider:
    """Replays recorded ``/api/generate`` payloads. Opens no socket.

    Give it the same dictionaries a provider returns -- that is the point.
    Raise a failure instead by passing an exception in place of a payload.
    """

    payloads: list[Mapping[str, Any] | Exception]
    model: str = "scripted"
    name: str = "scripted"
    calls: int = 0

    def options(self) -> dict[str, Any]:
        return {"scripted": True}

    def generate(self, *, system: str, user: str) -> ProviderReply:
        del system, user  # recorded replies do not depend on the prompt
        if self.calls >= len(self.payloads):
            raise GenerationFailed("scripted provider is exhausted")
        item = self.payloads[self.calls]
        self.calls += 1
        if isinstance(item, Exception):
            raise item
        return parse_generate_payload(item, model_requested=self.model)
