"""Classify a destination domain against the known-AI-service reference list.

Loads `data/ai_domains.yaml` -- see that file's header for provenance and
for why it is a versioned, best-effort list rather than a claimed-exhaustive
one. Matching is domain-only: a gateway_http record contributes `HTTPHost`
or the host of `URL`; a gateway_network record contributes `SNI` or
`ResolvedFQDN` -- see parser.py. This module never receives a path.

Ported from the catalogue's `squid` connector
(`integrations/squid/src/squid_neomundi/classifier.py`) -- same matching
logic, same reference-list shape -- rather than imported, per this
catalogue's convention that no integration depends on another's package.
"""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

import yaml

_DATA_PACKAGE = "cloudflare_one_neomundi.data"
_DATA_FILE = "ai_domains.yaml"


@dataclass(frozen=True, slots=True)
class DomainRule:
    vendor: str
    kind: str
    source: str
    domain: str | None = None
    domain_pattern: str | None = None

    def matches(self, domain: str) -> bool:
        domain = domain.lower().rstrip(".")
        if self.domain is not None:
            target = self.domain.lower()
            return domain == target or domain.endswith("." + target)
        if self.domain_pattern is not None:
            return fnmatch.fnmatchcase(domain, self.domain_pattern.lower())
        return False  # pragma: no cover -- load_rules() refuses this shape


@dataclass(frozen=True, slots=True)
class ClassificationResult:
    vendor: str
    kind: str
    matched_domain: str


class AIdomainClassifier:
    """Matches a logged domain against the reference list, first match wins.

    Rules are checked in file order. Two rules matching the same real
    domain is a reference-list defect (ambiguous attribution), not
    something this class resolves by guessing -- `load_rules` refuses to
    build a classifier from a list containing an exact-domain duplicate.
    """

    def __init__(self, rules: tuple[DomainRule, ...]) -> None:
        self._rules = rules

    @classmethod
    def from_default_list(cls) -> AIdomainClassifier:
        text = resources.files(_DATA_PACKAGE).joinpath(_DATA_FILE).read_text(encoding="utf-8")
        return cls(load_rules(text))

    @classmethod
    def from_file(cls, path: str | Path) -> AIdomainClassifier:
        text = Path(path).read_text(encoding="utf-8")
        return cls(load_rules(text))

    def classify(self, domain: str | None) -> ClassificationResult | None:
        if not domain:
            return None
        for rule in self._rules:
            if rule.matches(domain):
                return ClassificationResult(
                    vendor=rule.vendor, kind=rule.kind, matched_domain=domain
                )
        return None


class ReferenceListError(ValueError):
    """The reference-list file does not have the shape this module requires."""


def load_rules(yaml_text: str) -> tuple[DomainRule, ...]:
    payload = yaml.safe_load(yaml_text) or {}
    if not isinstance(payload, dict) or not isinstance(payload.get("domains"), list):
        raise ReferenceListError("expected a mapping with a top-level 'domains' list")

    rules: list[DomainRule] = []
    seen_exact: set[str] = set()
    for i, raw in enumerate(payload["domains"]):
        if not isinstance(raw, dict):
            raise ReferenceListError(f"domains[{i}] is not a mapping")
        vendor = raw.get("vendor")
        kind = raw.get("kind")
        source = raw.get("source")
        domain = raw.get("domain")
        pattern = raw.get("domain_pattern")
        if not vendor or kind not in {"api", "web"} or not source:
            raise ReferenceListError(
                f"domains[{i}] ({vendor!r}) must carry vendor, kind in {{'api','web'}}, and source"
            )
        if bool(domain) == bool(pattern):
            raise ReferenceListError(
                f"domains[{i}] ({vendor!r}) must carry exactly one of domain / domain_pattern"
            )
        if domain:
            key = str(domain).lower()
            if key in seen_exact:
                raise ReferenceListError(f"domain {domain!r} is declared more than once")
            seen_exact.add(key)
        rules.append(
            DomainRule(
                vendor=str(vendor),
                kind=str(kind),
                source=str(source),
                domain=str(domain) if domain else None,
                domain_pattern=str(pattern) if pattern else None,
            )
        )
    return tuple(rules)
