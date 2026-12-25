"""Classify a discovered app's domains against the known-AI-service reference list.

Loads `data/ai_domains.yaml` -- same list as `squid`, `cloudflare-one`
and `palo-alto-ai-access` (ported, not imported, per this catalogue's
convention). Unlike those three, one app here can carry *several*
domains (see models.py) -- `classify_any` below tries each in turn and
returns the first match, same first-match-wins rule as the single-domain
classifiers.
"""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

import yaml

_DATA_PACKAGE = "defender_cloud_apps_neomundi.data"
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
    """Matches a domain against the reference list, first match wins."""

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

    def classify_any(self, domains: tuple[str, ...]) -> ClassificationResult | None:
        """Try each of an app's domains in order, first match wins.

        An app with several domains (e.g. a web front-end and a
        separate API host) is classified by whichever domain this
        module's reference list actually recognizes -- not by picking
        one domain as "the" domain the way `palo_alto_ai_access_neomundi`
        can, since Defender for Cloud Apps' schema does not single one
        out.
        """
        for domain in domains:
            match = self.classify(domain)
            if match is not None:
                return match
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
